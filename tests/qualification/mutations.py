#!/usr/bin/env python3
"""Prove the oracle rejects representative regressions in disposable source copies."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
MUTATIONS = [
    ("empty-is-success", "src/outcome.kujo",
     'reason = "no assertions completed"', 'verdict = "pass"',
     "all_skip"),
    ("discard-late-failure", "src/outcome.kujo",
     "if len(results) == 1 && requested == 1 && minimum == 1 { return first }",
     "if len(results) > 0 { return first }", "repeats"),
    ("ignore-case-regression", "src/eval_core.kujo",
     'if old_state == "passed" && new_state == "failed" { regression = true }',
     'if old_state == "passed" && new_state == "failed" { regression = false }', "swapped"),
]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kujo", default="kujo")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = []
    for label, file, before, after, fixture in MUTATIONS:
        with tempfile.TemporaryDirectory(prefix="eval-mutant-") as folder:
            source = Path(folder)
            shutil.copytree(ROOT / "src", source / "src")
            shutil.copy2(ROOT / "main.kujo", source / "main.kujo")
            target = source / file
            original = target.read_text()
            assert original.count(before) == 1
            target.write_text(original.replace(before, after))
            process = subprocess.run(
                [sys.executable, str(ROOT / "tests/qualification/qualify.py"),
                 "--source-root", folder, "--kujo", args.kujo, "--only", fixture],
                capture_output=True, text=True, timeout=90, check=False)
            result = json.loads(process.stdout)["results"][0]
            detected = process.returncode == 1 and result["diagnostic"].startswith(("AssertionError", "KeyError"))
            report.append({"mutation": label, "fixture": fixture, "detected": detected,
                           "diagnostic": result["diagnostic"]})
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
    return int(not all(item["detected"] for item in report))

if __name__ == "__main__":
    raise SystemExit(main())
