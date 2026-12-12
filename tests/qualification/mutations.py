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
    ("ignore-directory-content", "src/checks.kujo",
     'else if left[relative] != right[relative] { different = push(different, relative) }',
     'else if false { different = push(different, relative) }', "directory_tree_evidence"),
    ("collapse-numeric-types", "src/checks.kujo",
     'if expected_type == "number" { return actual == "int" || actual == "float" }',
     'if expected_type == "number" || expected_type == "int" { return actual == "int" || actual == "float" }',
     "json_numeric_type_evidence"),
    ("skip-cohort-validation", "src/receipt.kujo",
     'if !cohort_matches_run(data, rows, lifecycle, policy, coverage_check) {',
     'if false {', "receipt_cohort_consistency"),
    ("ignore-comparison-counts", "src/eval_core.kujo",
     'if type(observed) != "int" || observed != counts[field] {',
     'if false {', "compare_rejects_inconsistent_observations"),
    ("hide-unreadable-history", "main.kujo",
     'if prior_history["ok"] == false { print(to_json(prior_history)); exit(2) }',
     'if prior_history["ok"] == false { prior_history = make_result(true, "", {"entries": []}) }',
     "keep_unreadable_history"),
    ("ignore-cached-projection-disagreement", "main.kujo",
     "if get(projection, key, null) != outcome[key] {", "if false {",
     "reject_inconsistent_cached_projection"),
    ("skip-receipt-identity-validation", "src/receipt.kujo",
     "if !valid_recorded_identity(identity) {", "if false {", "receipt_identity_structure"),
    ("reset-inherited-command-policy", "src/config.kujo",
     'return sparse', 'return {...sparse, "require_command_policy": false}', "partial_stage_inherits_settings"),
    ("allow-dependent-after-failed-cleanup", "src/eval_core.kujo",
     "if cleanup_passed { passed_names[test_name] := true }", "passed_names[test_name] := true",
     "cleanup_controls_dependencies_and_stop"),
    ("prefetch-across-snapshot-updates", "src/eval_core.kujo",
     '(check == "snapshot_matches" && (update_snapshots || snapshot_update_requested(get(params, "update", false))))',
     "false", "snapshot_update_preserves_read_order"),
    ("drop-retry-prerequisites", "src/eval_core.kujo",
     "failed_index = include_retry_prerequisites(tests, selection, failed_index)", "failed_index = original",
     "retry_selects_transitive_prerequisites"),
    ("ignore-trial-execution-errors", "src/receipt.kujo",
     'get(trial, "execution_errors", null) != observed["execution_errors"] { return false }',
     'false { return false }', "receipt_reconciles_trial_execution_counters"),
    ("ignore-bound-external-report-bytes", "src/checks.kujo",
     'if bound_artifact != "" && artifact_digest != bound_artifact {', 'if false {',
     "strict_external_bytes_match_bound_artifact"),
    ("trim-literal-text", "src/checks.kujo",
     'if type(value) != "string" { return "" }\n\treturn value\n}',
     'if type(value) != "string" { return "" }\n\treturn trim(value)\n}',
     "literal_text_whitespace"),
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
            diagnostic = result.get("diagnostic", "")
            detected = process.returncode == 1 and diagnostic.startswith(("AssertionError", "KeyError"))
            report.append({"mutation": label, "fixture": fixture, "detected": detected,
                           "diagnostic": diagnostic})
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
    return int(not all(item["detected"] for item in report))

if __name__ == "__main__":
    raise SystemExit(main())
