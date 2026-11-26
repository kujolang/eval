#!/usr/bin/env python3
"""Validate actual Eval projections with the checked-out Dispatch consumer."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PROBE = """from src.core.control import validate_evaluation_result
raw := parse_json(read_file(args()[0]))
validated := validate_evaluation_result(raw)
print(to_json(validated))
"""

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dispatch_root", type=Path)
    parser.add_argument("--kujo", default="kujo")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    outputs = []
    with tempfile.TemporaryDirectory(prefix="eval-dispatch-projection-") as temp:
        cwd = Path(temp)
        shutil.copytree(args.dispatch_root.resolve() / "src", cwd / "src")
        (cwd / "probe.kujo").write_text(PROBE)
        (cwd / "present").touch()
        cases = [
            ("assertion-pass", "present", {}, 0, "pass", "completed"),
            ("assertion-fail", "absent", {}, 1, "fail", "completed"),
            ("selection-blocked", "present", {"skip": True}, 2, "indeterminate", "blocked"),
            ("setup-error", "present", {}, 2, "indeterminate", "error"),
        ]
        for name, subject, options, code, verdict, status in cases:
            config = {
                "name": name, "tests": [{"name": "fixture", "check": "file_exists",
                                        "params": {"path": subject}, **options}],
            }
            if name == "setup-error":
                config["setup"] = "false"
            (cwd / "eval.json").write_text(json.dumps(config))
            evaluation = subprocess.run([args.kujo, "run", str(ROOT / "main.kujo"), "run", "eval.json",
                                         "--json", "--output-dir", name],
                                        cwd=cwd, capture_output=True, text=True, timeout=30)
            assert evaluation.returncode == code, evaluation.stderr
            checked = subprocess.run([args.kujo, "run", "probe.kujo", name + "/evaluation-result.json"],
                                     cwd=cwd, capture_output=True, check=True, text=True, timeout=30)
            raw = json.loads(checked.stdout)
            assert raw["ok"], raw
            assert raw["result"]["verdict"] == verdict and raw["result"]["evaluation_status"] == status
            outputs.append({"fixture": name, "eval_exit": code, "dispatch_accepted": True,
                            "verdict": verdict, "evaluation_status": status})
    report = {"dispatch_revision": subprocess.check_output(
        ["git", "-C", args.dispatch_root, "rev-parse", "HEAD"], text=True).strip(),
        "results": outputs}
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
if __name__ == "__main__":
    main()
