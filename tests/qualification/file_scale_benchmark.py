#!/usr/bin/env python3
"""Time the 1,000-case file stress fixture and its full CLI path on two revisions."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
from statistics import median
import subprocess
import tempfile
from time import perf_counter

CASES = 1000
PROBE = """from src.config import load_config
from src.eval_core import run_loaded_suite
started := time()
loaded := load_config("suite.json")
admitted := time()
result := run_loaded_suite(loaded, {"quiet": true})
finished := time()
print(to_json({"admission_ms": admitted - started, "execution_ms": finished - admitted,
    "engine_ms": finished - started, "data": result["data"]}))
"""


def check_evidence(data):
    rows = data["test_results"]
    assert data["passed"] == data["total"] == len(rows) == CASES
    assert data["gate"]["verdict"] == "pass"
    for index, row in enumerate(rows):
        assert (row["id"], row["outcome"], row["details"]) == (
            f"t{index}", "passed", {"path": "kennel.toml", "exists": True}
        )
        assert len(row["definition_sha256"]) == 64
        assert len(row["attempts"]) == 1 and row["attempts"][0]["outcome"] == "passed"
        del row["attempts"][0]["duration_ms"]
    canonical = {key: data[key] for key in ("gate", "coverage", "outcomes", "test_results")}
    return hashlib.sha256(json.dumps(canonical, sort_keys=True).encode()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kujo", required=True)
    parser.add_argument("--baseline-root", type=Path, required=True)
    parser.add_argument("--candidate-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--samples", type=int, default=3, choices=range(1, 11))
    args = parser.parse_args()
    runtime = shutil.which(args.kujo)
    if not runtime:
        parser.error("Kujo runtime is unavailable")
    runtime = str(Path(runtime).resolve())
    roots = {"baseline": args.baseline_root, "candidate": args.candidate_root}
    suite = {"name": "stress-suite", "tests": [
        {"name": f"t{i}", "check": "file_exists", "params": {"path": "kennel.toml"}}
        for i in range(CASES)
    ]}
    with tempfile.TemporaryDirectory(prefix="eval-file-scale-") as folder:
        work = Path(folder)
        for arm, root in roots.items():
            target = work / arm
            target.mkdir()
            shutil.copytree(root / "src", target / "src")
            shutil.copy(root / "main.kujo", target)
            shutil.copy(root / "kennel.toml", target)
            (target / "suite.json").write_text(json.dumps(suite, separators=(",", ":")))
            (target / "probe.kujo").write_text(PROBE)
        samples = {arm: [] for arm in roots}
        fingerprints = set()
        reports = set()
        for i in range(args.samples + 1):
            for arm in (list(roots) if i % 2 == 0 else list(reversed(roots))):
                target = work / arm
                engine = json.loads(subprocess.check_output([runtime, "run", "probe.kujo"], cwd=target, timeout=120))
                fingerprints.add(check_evidence(engine.pop("data")))
                output_dir = target / f"run-{i}"
                started = perf_counter()
                output = subprocess.check_output(
                    [runtime, "run", "main.kujo", "run", "suite.json", "--json",
                     "--output-dir", output_dir.name], cwd=target, timeout=120
                )
                cli_ms = round((perf_counter() - started) * 1000, 1)
                saved = (output_dir / "last_run.json").read_bytes()
                assert output == saved + b"\n"
                receipt = json.loads((output_dir / "eval-receipt.json").read_bytes())
                assert receipt["result_sha256"] == hashlib.sha256(saved).hexdigest()
                fingerprints.add(check_evidence(json.loads(saved)["data"]))
                report = (output_dir / "eval-report.md").read_bytes()
                reports.add(re.sub(rb"\| Duration \| [0-9]+ms \|", b"| Duration | <measured> |", report))
                if i:
                    samples[arm].append({**engine, "cli_ms": cli_ms})
        assert len(fingerprints) == len(reports) == 1, "Evidence or report content diverged"
    receipt = {
        "runtime": subprocess.check_output([runtime, "--version"], text=True).strip(),
        "revisions": {arm: subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"], text=True).strip()
                      for arm, root in roots.items()},
        "cases": CASES,
        "method": "One warm-up pair followed by alternating timed pairs. CLI includes startup and publication.",
        "evidence_sha256": fingerprints.pop(),
        "matched_report_sha256_excluding_duration": hashlib.sha256(reports.pop()).hexdigest(),
        "samples": samples,
        "median_ms": {
            arm: {key: median(sample[key] for sample in runs) for key in runs[0]}
            for arm, runs in samples.items()
        },
    }
    args.output.write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()
