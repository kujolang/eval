#!/usr/bin/env python3
"""Measure ordinary CLI commands in fresh processes and validate their outputs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
import re
import shutil
from statistics import median
import subprocess
import tempfile
from time import perf_counter

from file_scale_benchmark import CASES, check_evidence


def invoke(runtime, root, args):
    start = perf_counter()
    result = subprocess.run([runtime, "run", "main.kujo", *args], cwd=root,
                            capture_output=True, timeout=120, check=True)
    return round((perf_counter() - start) * 1000, 1), result.stdout


def json_path(path):
    return json.loads(path.read_bytes())


def source_digest(root):
    paths = [root / "main.kujo", root / "kennel.toml", *sorted((root / "src").rglob("*.kujo"))]
    entries = {str(path.relative_to(root)): sha256(path.read_bytes()).hexdigest() for path in paths}
    return sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest()


def published_evidence(root, stdout, count, checksums):
    assert stdout == (root / "last_run.json").read_bytes() + b"\n"
    receipt = json_path(root / "eval-receipt.json")
    assert receipt["result_sha256"] == sha256(stdout[:-1]).hexdigest()
    saved = json.loads(stdout)["data"]
    assert saved["passed"] == saved["total"] == len(saved["test_results"]) == count
    assert saved["gate"]["verdict"] == "pass"
    assert json_path(root / "last_failures.json") == []
    assert json_path(root / "cli-summary.json")["exit_code"] == 0
    manifest = json_path(root / "artifact-manifest.json")
    if checksums:
        entries = manifest["checksums"]["entries"]
        assert len(entries) == len(manifest["artifacts"])
        for entry in entries:
            path = root.parent / entry["path"]
            assert sha256(path.read_bytes()).hexdigest() == entry["sha256"]
    if count == CASES:
        report = (root / "eval-report.md").read_bytes()
        report = re.sub(rb"\| Duration \| [0-9]+ms \|", b"| Duration | <measured> |", report)
        return check_evidence(saved), sha256(report).hexdigest()


def inspect(name, output, root):
    if name == "version":
        assert output.startswith(b"Eval v")
        return output.decode()
    value = json.loads(output)
    if name == "list_checks":
        assert "file_exists" in value["checks"]
        return value
    assert value["ok"] is True, value
    data = value["data"]
    if name.startswith("lint_"):
        count = CASES if name.endswith("1000") else 1
        assert data["diagnostics"] == []
        assert len(data["config"]["tests"]) == count
        return data["config"]
    if name == "dry_run_1000":
        assert data["test_count"] == data["planned_cases"] == CASES
        assert data["test_names"] == [f"t{i}" for i in range(CASES)]
        return data
    if name == "report_1000":
        assert data["from_cache"] and data["report_incremental_cache_hit"]
        assert data["results"] == json_path(root / "seed" / "last_run.json")
        return data["report_incremental_unchanged_sections"]
    if name == "compare_1000":
        assert data["eligibility"] == "compatible" and data["differences"] == []
        assert len(data["cases"]) == CASES
        assert all(case["change"] == "unchanged" and case["after"] == "passed"
                   for case in data["cases"])
        return data
    if name == "verify_manifest":
        manifest = json_path(root / "seed" / "artifact-manifest.json")
        entries = manifest["checksums"]["entries"]
        assert data["verified_count"] == len(entries) == len(manifest["artifacts"]) > 0
        for entry in entries:
            assert sha256((root / entry["path"]).read_bytes()).hexdigest() == entry["sha256"]
        return data["algorithm"]
    if name == "verify_receipt":
        assert data["integrity"] == "sha256" and data["verdict"] == "pass"
        return data["verdict"]


def prepare(root, source, runtime):
    shutil.copytree(source / "src", root / "src")
    for filename in ("main.kujo", "kennel.toml"):
        shutil.copy(source / filename, root)
    tests = [{"name": f"t{i}", "check": "file_exists", "params": {"path": "kennel.toml"}}
             for i in range(CASES)]
    for size, name in ((1, "small"), (CASES, "scale")):
        (root / f"{name}.json").write_text(json.dumps({"name": name, "tests": tests[:size]}))
    _, output = invoke(runtime, root, ("run", "scale.json", "--json", "--artifact-checksums",
                                      "--output-dir", "seed"))
    fingerprint = published_evidence(root / "seed", output, CASES, True)
    shutil.copy(root / "seed" / "last_run.json", root / "comparison.json")
    # Prime the incremental cache. The timed report still verifies retained artifacts.
    invoke(runtime, root, ("report", "scale.json", "--json", "--incremental", "--output-dir", "seed"))
    return fingerprint


COMMANDS = {
    "version": ("version",),
    "list_checks": ("list-checks", "--json"),
    "lint_small": ("lint", "small.json", "--json"),
    "lint_1000": ("lint", "scale.json", "--json"),
    "dry_run_1000": ("run", "scale.json", "--dry-run", "--json"),
    "run_small": ("run", "small.json", "--json"),
    "run_1000": ("run", "scale.json", "--json", "--artifact-checksums"),
    "report_1000": ("report", "scale.json", "--json", "--incremental", "--output-dir", "seed"),
    "compare_1000": ("compare", "seed/last_run.json", "comparison.json", "--json"),
    "verify_receipt": ("verify-receipt", "seed/eval-receipt.json", "--json"),
    "verify_manifest": ("verify-manifest", "--output-dir", "seed", "--json"),
}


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
    revisions = {
        arm: subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"], text=True).strip()
        for arm, root in roots.items()
    }
    timings = {name: {arm: [] for arm in roots} for name in COMMANDS}
    with tempfile.TemporaryDirectory(prefix="eval-cli-latency-") as tmp:
        work = Path(tmp)
        seeds = [prepare(work / arm, root, runtime) for arm, root in roots.items()]
        sources = {arm: source_digest(work / arm) for arm in roots}
        assert seeds[0] == seeds[1], "The seed runs produced different evidence"
        for name, command in COMMANDS.items():
            expected = {}
            for i in range(args.samples + 1):
                for arm in (list(roots) if i % 2 == 0 else list(reversed(roots))):
                    root = work / arm
                    out = f"{name}-{i}"
                    running = name in ("run_small", "run_1000")
                    command_args = (*command, "--output-dir", out) if running else command
                    duration, stdout = invoke(runtime, root, command_args)
                    if running:
                        count = CASES if name == "run_1000" else 1
                        observed = published_evidence(root / out, stdout, count, count == CASES)
                        if count == CASES:
                            assert observed == seeds[0]
                    else:
                        observed = inspect(name, stdout, root)
                    expected[arm] = observed
                    if i:
                        timings[name][arm].append(duration)
                assert expected["baseline"] == expected["candidate"], f"{name} evidence diverged"
    receipt = {
        "runtime": subprocess.check_output([runtime, "--version"], text=True).strip(),
        "platform": platform.platform(),
        "revisions": revisions,
        "source_sha256": sources,
        "cases": CASES,
        "method": "Warm-up pair then alternating baseline and candidate process launches. "
                  "Wall time includes startup, output capture and complete artifact publication.",
        "canonical_evidence_sha256": seeds[0][0],
        "report_sha256_excluding_duration": seeds[0][1],
        "samples_ms": timings,
        "median_ms": {name: {arm: median(samples) for arm, samples in arms.items()}
                      for name, arms in timings.items()},
    }
    args.output.write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()
