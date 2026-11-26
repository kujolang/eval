#!/usr/bin/env python3
"""Independent release-input verifier for a strict, single-trial Eval receipt.

A controlled runner supplies the expected receipt digest. This verifier runs
without Kujo. The calling workflow owns approval and actual release decisions.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

def require(condition, message):
    if not condition:
        raise ValueError(message)

def bounded_bytes(path, limit):
    require(path.is_file() and not path.is_symlink(), "Expected a regular artifact")
    with path.open("rb") as handle:
        data = handle.read(limit + 1)
    require(len(data) <= limit, "Artifact exceeds its verification limit")
    return data

def workspace_artifact(root, name):
    relative = Path(name)
    require(not relative.is_absolute() and relative.parts and
            all(part not in (".", "..") for part in relative.parts),
            "Invalid workspace artifact path")
    current = root
    for part in relative.parts:
        current = current / part
        require(not current.is_symlink(), "Workspace evidence traverses a symlink")
    require(current.resolve().is_relative_to(root.resolve()), "Evidence escaped the workspace")
    return current

def verify(receipt_path, expected_sha256, workspace):
    raw = bounded_bytes(receipt_path, 1024 * 1024)
    require(sha256(raw).hexdigest() == expected_sha256, "Receipt differs from trusted digest")
    receipt = json.loads(raw)
    require(receipt["schema"] == "kujo.eval-receipt/v1", "Unsupported receipt schema")
    result = bounded_bytes(receipt_path.with_name("last_run.json"), 64 * 1024 * 1024)
    require(sha256(result).hexdigest() == receipt["result_sha256"], "Result digest disagrees")
    run = json.loads(result)["data"]
    for key in ("run_id", "suite_id", "definition_sha256", "identity", "coverage", "gate", "evidence_verified"):
        require(run[key] == receipt[key], f"Inconsistent {key}")
    require(run["gate"]["mode"] == "strict" and run["gate"]["verdict"] == "pass", "Strict passing gate required")
    require(not run.get("trials"), "This consumer accepts exactly one trial")
    require(run["evidence_verified"] is True, "Producer did not verify evidence")
    rows = run["test_results"]
    require(len({case["id"] for case in rows}) == len(rows), "Duplicate case identity")
    for case in rows:
        require(case["passed"] == (case["outcome"] == "passed") and
                case["skipped"] == (case["outcome"] == "skipped"), "Contradictory case")
    required = [case for case in rows if case["requirement"] == "mandatory"]
    require(required and all(case["outcome"] == "passed" for case in required),
            "Required cases failed or did not run")
    require(run["coverage"]["mandatory"] == run["coverage"]["mandatory_passed"] == len(required),
            "Required-case counts do not match")
    require(all(op["outcome"] == "passed" for op in run["lifecycle"]), "Lifecycle did not complete")
    identity = run["identity"]
    require(all(len(identity["context"][key]) == 64 for key in
                ("oracle_sha256", "environment_sha256", "runtime_sha256")), "Missing pinned context")
    for artifact in [identity["subject"], *identity["evidence"]]:
        path = workspace_artifact(workspace, artifact["path"])
        require(sha256(bounded_bytes(path, 16 * 1024 * 1024)).hexdigest() == artifact["sha256"],
                "Bound evidence has changed")
    return {"accepted": True, "run_id": run["run_id"], "mandatory_verified": len(required)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.receipt, args.sha256, args.workspace)))
    except (ValueError, OSError, KeyError, TypeError) as error:
        print(json.dumps({"accepted": False, "error": str(error)}))
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
