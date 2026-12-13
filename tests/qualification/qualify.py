#!/usr/bin/env python3
"""Exercise the real CLI against independent expectations in disposable directories."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import signal
import sys
import time
import tempfile
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[2]

def file_case(name, exists=True, **policy):
    return {"name": name, "check": "file_exists", "params": {
        "path": "present" if exists else "missing"}, **policy}

def command_case(name, command, **policy):
    return {"name": name, "check": "command_succeeds", "params": {"command": command, "allowed_commands": ["test", "touch", "false"]}, **policy}

class Driver:
    def __init__(self, runtime, cwd, source):
        self.runtime = runtime
        self.source = source
        self.cwd = cwd
        self.path = cwd / "suite.json"
        self.path.with_name("present").write_text("known input\n")
        self.output = cwd / "out"

    def run(self, checks, *options, **settings):
        self.path.write_text(json.dumps({"name": "qualification", "tests": checks, **settings}))
        process = self.cli("run", str(self.path), "--json", *options)
        try:
            data = json.loads(process.stdout)["data"]
        except ValueError as exc:
            raise ValueError(f"exit={process.returncode} stdout={process.stdout[:200]} stderr={process.stderr[:300]}") from exc
        return process, data

    def cli(self, *args):
        return subprocess.run([self.runtime, "run", str(self.source / "main.kujo"), *args],
                              cwd=self.cwd, capture_output=True, text=True, timeout=35)

    def read(self, name):
        return (self.output / name).read_text()

    def summary(self):
        return json.loads(self.read("summary.json"))

def passing(d):
    run, data = d.run([file_case("pass")], "--output-dir", "out")
    assert run.returncode == 0 and data["passed"] == 1

def mixed(d):
    run, data = d.run([file_case("pass"), file_case("bad", False)], "--output-dir", "out")
    assert run.returncode == 1 and data["passed"] == data["failed"] == 1
    assert "50%" in d.read("eval-report.md") and d.summary()["pass_rate"] == 50

def mixed_skip(d):
    run, data = d.run([file_case("pass"), file_case("skip", skip=True)], "--output-dir", "out")
    assert run.returncode == 0 and data["passed"] == 1
    assert data["test_results"][1]["passed"] is False
    assert data["test_results"][1]["outcome"] == "skipped"
    assert d.summary()["executed_pass_rate"] == 100

def all_skip(d):
    run, data = d.run([file_case("skip", skip=True)], "--output-dir", "out")
    assert run.returncode == 2 and data["gate"]["verdict"] == "inconclusive"
    assert d.summary()["status"] == "INCONCLUSIVE"

def filtered(d):
    run, data = d.run([file_case("pass")], "--output-dir", "out", "--filter", "absent")
    assert run.returncode == 2 and data["coverage"]["executed"] == 0

def empty(d):
    run, _ = d.run([], "--output-dir", "out")
    assert run.returncode == 2

def setup(d):
    run, data = d.run([file_case("stale")], "--output-dir", "out", setup="false")
    assert run.returncode == 2 and data["passed"] == 0
    assert data["test_results"][0]["outcome"] == "blocked"
    assert data["lifecycle"][0]["outcome"] == "evaluator_error"

def teardown(d):
    run, data = d.run([file_case("pass")], "--output-dir", "out", teardown="false")
    assert run.returncode == 2 and data["passed"] == 1
    assert data["lifecycle"][-1]["outcome"] == "evaluator_error"

def stopped(d):
    run, data = d.run([file_case("bad", False), file_case("unvisited")],
                      "--output-dir", "out", stop_on_failure=True)
    assert run.returncode == 1 and data["test_results"][1]["outcome"] == "not_executed"

def repeats(d):
    run, data = d.run([command_case("once", "test ! -e marker && touch marker")],
                      "--output-dir", "out", "--repeat", "2")
    assert run.returncode == 1 and data["failed"] == 1
    assert [t["gate"]["verdict"] for t in data["trials"]] == ["pass", "fail"]
    assert json.loads(d.read("last_failures.json")) == ["once"]

def retries(d):
    run, data = d.run([command_case("recover", "test -e marker || (touch marker && false)", retry=1)],
                      "--output-dir", "out")
    assert run.returncode == 0 and data["passed"] == 1
    assert [a["outcome"] for a in data["test_results"][0]["attempts"]] == ["failed", "passed"]

def swapped(d):
    checks = [file_case("first"), file_case("second", False)]
    d.run(checks, "--output-dir", "out")
    shutil.copy(d.output / "last_run.json", d.cwd / "before.json")
    (d.cwd / "present").unlink()
    (d.cwd / "missing").touch()
    d.run(checks, "--output-dir", "out")
    process = d.cli("compare", "before.json", "out/last_run.json", "--json")
    result = json.loads(process.stdout)["data"]
    assert result["regression"] and result["improvement"]

def all_fail(d):
    run, data = d.run([file_case("first", False), file_case("second", False)], "--output-dir", "out")
    assert run.returncode == 1 and data["outcomes"]["failed"] == 2
    assert d.summary()["executed_pass_rate"] == 0
    assert json.loads(d.read("evaluation-result.json"))["verdict"] == "fail"
    assert json.loads(d.read("last_failures.json")) == ["first", "second"]

def dry_plan(d):
    checks = [file_case("other"), file_case("check z"), file_case("check skipped", skip=True),
              file_case("check a"), file_case("check excluded")]
    run, plan = d.run(checks, "--output-dir", "out", "--filter", "check",
                      "--exclude", "excluded", "--dry-run")
    assert run.returncode == 0 and plan["test_names"] == ["check z", "check a"]
    assert plan["test_count"] == 2 and plan["planned_cases"] == 5
    assert not d.output.exists()


def dry_plan_explains_selection_and_coverage(d):
    checks = [
        file_case("dependent", depends_on=["prerequisite"], groups=["release"]),
        file_case("skip via policy", skip=True, skip_reason="fixture intentionally omitted"),
        file_case("prerequisite", skip=True, requirement="optional"),
        file_case("eligible", groups=["release"]),
    ]
    run, compact = d.run(checks, "--output-dir", "preview", "--snapshot-dir", "baselines", "--dry-run",
                         "--repeat", "2", acceptance={"required_groups": ["release", "missing"],
                                                     "minimum_execution_percent": 50, "minimum_trials": 3},
                         setup="touch would-have-run")
    assert run.returncode == 0 and not (d.cwd / "preview").exists() and not (d.cwd / "would-have-run").exists()
    assert compact["output_dir"] == "preview" and compact["snapshot_dir"] == "baselines"
    assert compact["summary_channel_path"] == "preview/cli-summary.json"
    assert compact["requested_trials"] == 2 and "cases" not in compact
    assert compact["acceptance"]["minimum_trials"] == 3
    assert compact["coverage"] == {"planned": 4, "eligible": 1, "maximum_execution_percent": 25,
                                   "mandatory": 3, "mandatory_eligible": 1,
                                   "required_groups": {"release": {"planned": 2, "eligible": 1},
                                                       "missing": {"planned": 0, "eligible": 0}}}
    assert {issue["code"] for issue in compact["known_blockers"]} == {
        "minimum_trials", "minimum_execution_percent", "required_group"}
    _, verbose = d.run(checks, "--dry-run", "--verbose")
    assert [(row["name"],row["schedule"]) for row in verbose["cases"]] == [
        ("prerequisite","skipped"),("dependent","blocked"),("skip via policy","skipped"),("eligible","eligible")]
    assert verbose["cases"][1]["unavailable_dependencies"] == ["prerequisite"]
    assert verbose["cases"][2]["reason"] == "fixture intentionally omitted"
    assert "gate" not in verbose and "test_results" not in verbose


def dry_plan_checks_strict_admission_without_running(d):
    (d.cwd / "used").mkdir()
    (d.cwd / "used/last_run.json").write_text('{"marker":"untouched"}')
    checks = [{"name": "snapshot", "check": "snapshot_matches", "params": {"name": "gold", "content": "new"}}]
    flags = ("--output-dir", "used", "--dry-run")
    run, plan = d.run(checks, *flags, "--update-snapshots", acceptance={"mode": "strict"}, setup="touch should-not-run")
    assert run.returncode == 0
    assert {issue["code"] for issue in plan["known_blockers"]} == {
        "identity", "strict_snapshot_update", "strict_output_in_use"}
    assert (d.cwd / "used/last_run.json").read_text() == '{"marker":"untouched"}'
    assert not (d.cwd / "used/.eval-publish.lock").exists() and not (d.cwd / "should-not-run").exists()
    opts = identity(d)
    run, plan = d.run([file_case("ready")], *opts, "--output-dir", "new", "--dry-run", acceptance={"mode": "strict"})
    assert run.returncode == 0 and plan["known_blockers"] == []
    assert plan["coverage"]["maximum_execution_percent"] == 100 and not (d.cwd / "new").exists()
    for invalid_path in ("suite.json", "missing/summary.json", "new/last_run.json"):
        run, plan = d.run([file_case("ready")], "--output-dir", "new", "--summary-channel-path", invalid_path, "--dry-run")
        assert run.returncode == 0 and [issue["code"] for issue in plan["known_blockers"]] == ["summary_channel_path"]
        assert not (d.cwd / "new").exists() and not (d.cwd / "missing").exists()


def missing_executable(d):
    run, data = d.run([{"name": "missing executable", "check": "command_succeeds",
                                   "params": {"command": "eval-fixture-program-unavailable"}}],
                      "--output-dir", "out", allowed_commands=["eval-fixture-program-unavailable"])
    assert run.returncode == 2 and data["outcomes"]["evaluator_error"] == 1
    assert data["failed"] == 0
    assert json.loads(d.read("last_failures.json")) == []

def interrupted_command(d):
    run, data = d.run([{"name": "deadline", "check": "command_succeeds", "timeout_seconds": 1,
                                   "params": {"command": "sleep 2"}}],
                      "--output-dir", "out", allowed_commands=["sleep"])
    assert run.returncode == 2 and data["outcomes"]["timed_out"] == 1
    assert json.loads(d.read("evaluation-result.json"))["evaluation_status"] == "error"

def duplicate(d):
    run, _ = d.run([file_case("first", id="same"), file_case("second", id="same")],
                   "--output-dir", "out")
    assert run.returncode == 2 and not d.output.exists()

def digest(data):
    return hashlib.sha256(data).hexdigest()

def identity(d, evidence=(), subject_id="candidate", subject_path="present"):
    (d.cwd / "identity.json").write_text(json.dumps({
        "subject": {"id": subject_id, "path": subject_path, "sha256": digest((d.cwd / subject_path).read_bytes())},
        "environment_sha256": digest(b"qualification environment descriptor"),
        "runtime_sha256": digest(Path(d.runtime).read_bytes()),
        "oracle_sha256": digest(b"independent qualification oracle"),
        "evidence": evidence,
    }))
    return ("--identity", "identity.json")

def strict_exclusions(d):
    options = identity(d)
    policy = {"mode": "strict"}
    run, data = d.run([file_case("mandatory"), file_case("optional", requirement="optional", skip=True)],
                      "--output-dir", "out", *options, acceptance=policy)
    assert run.returncode == 0 and data["coverage"]["mandatory"] == 1
    run, data = d.run([file_case("mandatory", skip=True), file_case("other", requirement="optional")],
                      "--output-dir", "excluded", *options, acceptance=policy)
    assert run.returncode == 2 and data["coverage"]["mandatory_passed"] == 0
    run, data = d.run([file_case("mandatory")], "--output-dir", "empty-filter",
                      *options, "--filter", "does not match", acceptance=policy)
    assert run.returncode == 2 and data["coverage"]["executed"] == 0

def missing_group(d):
    run, data = d.run([file_case("mandatory")], "--output-dir", "out",
                      *identity(d), acceptance={"mode": "strict", "required_groups": ["release"]})
    assert run.returncode == 2 and data["coverage"]["required_groups"]["release"]["planned"] == 0

def acceptance_rejects_unknown_fields(d):
    d.path.write_text(json.dumps({"name": "policy", "tests": [file_case("control")],
                                  "setup": "touch setup-ran",
                                  "acceptance": {"minimum_trial": 2}}))
    lint = d.cli("lint", str(d.path), "--json")
    assert lint.returncode == 1 and "minimum_trial" in lint.stdout
    run = d.cli("run", str(d.path), "--json", "--output-dir", "out")
    assert run.returncode == 2 and "minimum_trial" in json.loads(run.stdout)["error"]
    assert not (d.cwd / "setup-ran").exists() and not d.output.exists()

def required_groups_count_cases_once(d):
    checks = [file_case("first", groups=["release", "release", "other", "other"]),
              file_case("second", groups=["release"])]
    run, data = d.run(checks, "--output-dir", "out",
                      acceptance={"required_groups": ["release", "other"]})
    assert run.returncode == 0
    assert data["coverage"]["required_groups"] == {
        "release": {"planned": 2, "passed": 2}, "other": {"planned": 1, "passed": 1}}
    assert data["test_results"][0]["groups"] == ["release", "other"]
    assert d.cli("verify-receipt", "out/eval-receipt.json", "--json").returncode == 0

def dry_plan_applies_guardrails(d):
    command = command_case("producer", "touch setup-ran")
    del command["params"]["allowed_commands"]
    checks = [
        (command, {"require_command_policy": True}, "missing_policy_tests"),
        (file_case("presence"), {"path_policy_mode": "allowlist-required"}, "missing_path_policy_tests"),
    ]
    for case, settings, missing in checks:
        flags = ("--policy-stage", "ci", "--output-dir", "out")
        plan, data = d.run([case], *flags, "--dry-run", **settings)
        assert plan.returncode == 2 and data[missing] == [case["name"]]
        run, actual = d.run([case], *flags, **settings)
        assert run.returncode == 2 and actual[missing] == data[missing]
        assert not (d.cwd / "setup-ran").exists()
    plan, data = d.run([file_case("admitted")], "--policy-stage", "ci", "--dry-run",
                       path_policy_mode="allowlist-required", allowed_paths=["present"])
    assert plan.returncode == 0 and data["test_names"] == ["admitted"]

def freshness(d):
    evidence = [{"path": "fresh", "kind": "fresh", "sha256": digest(b"fresh")}]
    options = identity(d, evidence)
    (d.cwd / "fresh").write_bytes(b"fresh")
    check = {"name": "fresh", "check": "file_exists", "params": {"path": "fresh"}}
    run, stale = d.run([check], "--output-dir", "stale", *options, acceptance={"mode": "strict"})
    assert run.returncode == 2 and stale["outcomes"]["blocked"] == 1
    (d.cwd / "fresh").unlink()
    run, fresh = d.run([check], "--output-dir", "out", *options, acceptance={"mode": "strict"},
                       setup="printf fresh > fresh")
    assert run.returncode == 0 and fresh["evidence_verified"] is True

def signed_digest(d):
    options = identity(d)
    run, data = d.run([file_case("proof")], "--output-dir", "out", "--repeat", "2", *options,
                      acceptance={"mode": "strict"}, artifact_checksums=True)
    assert run.returncode == 0 and data["evidence_verified"] is True
    path = "out/eval-receipt.json"
    receipt = json.loads(d.read("eval-receipt.json"))
    assert receipt["resources"]["cost"] is None and receipt["resources"]["input_tokens"] is None
    known = digest((d.cwd / path).read_bytes())
    assert d.cli("verify-receipt", path, "--sha256", known).returncode == 0
    (d.cwd / "present").write_text("modified")
    assert d.cli("verify-receipt", path, "--sha256", known).returncode == 2
    (d.cwd / "present").write_text("known input\n")
    (d.output / "last_run.json").write_text("{}")
    assert d.cli("verify-receipt", path, "--sha256", known).returncode == 2
    (d.cwd / path).write_text("not JSON")
    assert d.cli("verify-receipt", path).returncode == 2

def external_report(d):
    input_digest = digest((d.cwd / "present").read_bytes())
    fixture = {"schema": "kujo.external-evaluator/v1", "input_sha256": input_digest,
               "evaluator": {"id": "python-oracle", "version": "1", "kind": "deterministic"},
               "verdict": "pass", "observations": {"input_tokens": None}}
    check = {"name": "independent oracle", "check": "external_result", "params": {
        "path": "grader.json", "evaluator_id": "python-oracle", "evaluator_version": "1",
        "input_sha256": input_digest}}
    (d.cwd / "grader.json").write_text(json.dumps(fixture))
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 0, run.stdout
    result = data["test_results"][0]["details"]["evaluator_reported_observations"]
    assert result["input_tokens"] is None and result["cost_usd_micros"] is None
    fixture["evaluator"]["version"] = "changed"
    (d.cwd / "grader.json").write_text(json.dumps(fixture))
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 2 and data["outcomes"]["invalid_input"] == 1

def model_output(d):
    (d.cwd / "answer.json").write_text('{"values":[{"result": 44.02}]}')
    check = {"name": "independent numeric correctness", "check": "json_value_equals",
             "params": {"path": "answer.json", "json_path": "values[0].result",
                        "expected": 44.0, "tolerance": 0.05}}
    run, _ = d.run([check], "--output-dir", "out")
    assert run.returncode == 0, run.stdout
    (d.cwd / "answer.json").write_text('{"values":[{"result": 45.0}]}')
    run, _ = d.run([check], "--output-dir", "out")
    assert run.returncode == 1

def baseline(d):
    d.run([file_case("passing"), file_case("removed", False)], "--output-dir", "out")
    first = d.cli("baseline", "out/last_run.json", "baseline.json")
    assert first.returncode == 0, first.stdout
    captured = json.loads(first.stdout)["data"]["sha256"]
    assert d.cli("baseline", "out/last_run.json", "baseline.json").returncode == 2
    d.run([file_case("passing")], "--output-dir", "out")
    result = d.cli("compare", "baseline.json", "out/last_run.json")
    comparison = json.loads(result.stdout)["data"]
    assert comparison["eligibility"] == "partially_comparable" and comparison["improvement"] is False
    assert [c["id"] for c in comparison["cases"] if c["change"] == "removed"] == ["removed"]
    assert d.cli("baseline", "out/last_run.json", "baseline.json",
                 "--previous-sha256", captured).returncode == 0
    assert digest((d.cwd / f"baseline.json.{captured}").read_bytes()) == captured

def incompatible_subjects(d):
    checks = [file_case("passing")]
    d.run(checks, "--output-dir", "a", *identity(d, subject_id="product-a"))
    d.run(checks, "--output-dir", "b", *identity(d, subject_id="product-b"))
    comparison = json.loads(d.cli("compare", "a/last_run.json", "b/last_run.json").stdout)["data"]
    assert comparison["eligibility"] == "incompatible"

def non_kujo_behavior(d):
    application = ROOT / "examples/assurance/checkout.py"
    program = d.cwd / application.name
    source = application.read_text()
    expression = "shipping = 0 if subtotal >= 5000 else 499"
    assert source.count(expression) == 1
    before_source = source.replace(expression, "shipping = 0 if net >= 5000 else 499")
    program.write_text(before_source)
    carts = [
        ("qualifying.json", {"items": [{"unit_cents": 2500, "quantity": 2}], "discount_cents": 500}, 0),
        ("unchanged.json", {"items": [{"unit_cents": 2000, "quantity": 2}]}, 499),
    ]
    checks = []
    evidence = []
    for name, payload, shipping in carts:
        (d.cwd / name).write_text(json.dumps(payload))
        evidence.append({"path": name, "kind": "immutable", "sha256": digest((d.cwd / name).read_bytes())})
        checks.append({"name": name, "check": "command_stdout_json_path_equals", "params": {
            "command": "python3 checkout.py " + name, "json_path": "shipping_cents",
            "expected": shipping, "expected_type": "int"}})
    policy = {"mode": "strict"}
    bad, result = d.run(checks, "--output-dir", "before", *identity(d, evidence, subject_path=program.name),
                        allowed_commands=["python3"], acceptance=policy)
    assert bad.returncode == 1 and result["failed"] == result["passed"] == 1
    program.write_text(source)
    good, result = d.run(checks, "--output-dir", "after", *identity(d, evidence, subject_path=program.name),
                         allowed_commands=["python3"], acceptance=policy)
    assert good.returncode == 0 and result["passed"] == 2
    result = json.loads(d.cli("compare", "before/last_run.json", "after/last_run.json").stdout)["data"]
    assert result["eligibility"] == "strictly_comparable"
    assert result["improvement"] and not result["regression"] and "subject_revision" in result["differences"]


def independent_release(d):
    run, _ = d.run([file_case("release")], "--output-dir", "out", *identity(d),
                  acceptance={"mode": "strict"})
    assert run.returncode == 0
    receipt = d.output / "eval-receipt.json"
    verifier = ROOT / "tests/qualification/verify_release.py"
    command = [sys.executable, str(verifier), str(receipt), "--workspace", str(d.cwd),
               "--sha256", digest(receipt.read_bytes())]
    verified = subprocess.run(command, capture_output=True, text=True, check=False)
    assert verified.returncode == 0 and json.loads(verified.stdout)["mandatory_verified"] == 1
    (d.cwd / "present").write_text("different")
    assert subprocess.run(command, capture_output=True, check=False).returncode == 1

def interrupted_run(d):
    d.path.write_text(json.dumps({"name": "interrupt", "setup": "touch started",
        "allowed_commands": ["touch", "sleep"], "tests": [
            {"name": "known wait", "check": "command_succeeds", "params": {"command": "sleep 8"}}]}))
    invocation = [d.runtime, "run", str(d.source / "main.kujo"), "run", str(d.path),
                  "--json", "--output-dir", "out"]
    with subprocess.Popen(invocation, cwd=d.cwd, start_new_session=True,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as process:
        try:
            end = time.monotonic() + 4
            while not (d.cwd / "started").exists() and time.monotonic() < end:
                time.sleep(0.025)
            assert (d.cwd / "started").exists()
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
            process.wait(timeout=3)
    assert process.returncode != 0
    if (d.output / "eval-receipt.json").exists():
        raw = json.loads(d.read("last_run.json"))["data"]
        assert raw["gate"]["verdict"] == "inconclusive" and raw["outcomes"]["cancelled"] == 1

def symlink_and_binary(d):
    content = bytes(range(256))
    (d.cwd / "image.dat").write_bytes(content)
    check = {"name": "binary integrity", "check": "file_sha256",
             "params": {"path": "image.dat", "expected": digest(content)}}
    run, _ = d.run([check], "--output-dir", "out")
    assert run.returncode == 0, run.stdout
    (d.cwd / "link.dat").symlink_to("image.dat")
    check["params"]["path"] = "link.dat"
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 2 and data["outcomes"]["invalid_input"] == 1

def missing_input(d):
    check = {"name": "artifact JSON", "check": "json_value_equals",
             "params": {"path": "missing.json", "json_path": "ok", "expected": True}}
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 2 and data["outcomes"]["evaluator_error"] == 1

def lifecycle_prefetch(d):
    (d.cwd / "value").write_text("stale")
    checks = [{"name": "fresh value", "check": "file_contains",
               "params": {"path": "value", "expected": "fresh"}}]
    run, data = d.run(checks, "--output-dir", "out", "--parallel-workers", "4",
                      before_each="printf fresh > value")
    assert run.returncode == 0 and data["parallel_used"] is False

def file_path_parity(d):
    filename = "Command timed out.txt"
    (d.cwd / filename).write_text("observed bytes\n")
    checks = [
        {"id": "exists", "name": "literal filename", "check": "file_exists", "params": {"path": filename}},
        {"id": "contents", "name": "real contents", "check": "file_contains",
         "params": {"path": filename, "expected": "observed bytes"}},
    ]
    expected = [("exists", "passed"), ("contents", "passed")]
    for workers, extra in [(1, {}), (8, {}), (8, {"before_each": "true"})]:
        run, data = d.run(checks, "--output-dir", "out", "--parallel-workers", str(workers), **extra)
        assert run.returncode == 0
        assert [(row["id"], row["outcome"]) for row in data["test_results"]] == expected
        assert all(len(row["definition_sha256"]) == 64 and row["attempts"][0]["outcome"] == "passed"
                   for row in data["test_results"])
    checks[1]["params"].update(expected="candidate-only text", cached_file_content="candidate-only text")
    for workers in (1, 8):
        run, data = d.run(checks, "--output-dir", "out", "--parallel-workers", str(workers))
        assert run.returncode == 1 and data["test_results"][1]["outcome"] == "failed"

def minimum_trials(d):
    checks = [file_case("control")]
    policy = {"minimum_trials": 2}
    run, data = d.run(checks, "--output-dir", "out", acceptance=policy)
    assert run.returncode == 2 and data["trial_summary"]["recorded"] == 1
    assert d.cli("verify-receipt", "out/eval-receipt.json").returncode == 0
    run, data = d.run(checks, "--output-dir", "out", "--repeat", "2", acceptance=policy)
    assert run.returncode == 0 and data["trial_summary"]["passed"] == 2
    assert d.cli("verify-receipt", "out/eval-receipt.json").returncode == 0

def public_suite_api_enforces_minimum_trials(d):
    shutil.copytree(d.source / "src", d.cwd / "src")
    entry = d.cwd / "probe.kujo"
    entry.write_text("""from src.eval_core import run_suite
opts := {"quiet": true}
print(to_json(run_suite("suite.json", opts)))
""")
    for minimum, verdict in ((1, "pass"), (2, "inconclusive")):
        d.path.write_text(json.dumps({"name": "api", "tests": [file_case("control")],
                                      "acceptance": {"minimum_trials": minimum}}))
        process = subprocess.run([d.runtime, "run", str(entry)], cwd=d.cwd,
                                 capture_output=True, text=True, timeout=35, check=True)
        data = json.loads(process.stdout)["data"]
        assert data["gate"]["verdict"] == verdict and data["passed"] == 1
        if minimum == 2:
            assert data["trial_summary"]["recorded"] == 1
            assert data["trials"][0]["gate"]["verdict"] == "pass"

def strict_negative_absence(d):
    check = {"name": "no marker in required log", "check": "file_does_not_contain",
             "params": {"path": "missing-log", "expected": "ERROR"}}
    run, data = d.run([check], "--output-dir", "out", *identity(d),
                      acceptance={"mode": "strict"})
    assert run.returncode == 2 and data["outcomes"]["evaluator_error"] == 1

def concurrent_publication(d):
    d.path.write_text(json.dumps({"name": "publication", "setup": "touch started",
        "tests": [{"name": "hold", "check": "command_succeeds", "params": {"command": "sleep 2"}}]}))
    args = [d.runtime, "run", str(d.source / "main.kujo"), "run", str(d.path),
            "--json", "--output-dir", "out"]
    with subprocess.Popen(args, cwd=d.cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:
        try:
            until = time.monotonic() + 4
            while not (d.cwd / "started").exists() and time.monotonic() < until:
                time.sleep(0.025)
            assert (d.cwd / "started").exists()
            second = subprocess.run(args, cwd=d.cwd, capture_output=True, text=True, timeout=5)
            assert second.returncode == 2 and "publication lease" in second.stdout
        finally:
            stdout, stderr = process.communicate(timeout=5)
    assert process.returncode == 0, stdout + stderr
    assert d.cli("verify-receipt", "out/eval-receipt.json").returncode == 0

def subjective_oracle(d):
    subject_digest = digest((d.cwd / "present").read_bytes())
    path = d.cwd / "judgment.json"
    path.write_text(json.dumps({
        "schema": "kujo.external-evaluator/v1",
        "evaluator": {"id": "rubric-judge", "version": "1", "kind": "model",
                      "provider": "fixture", "model": "saved-judgment", "rubric_sha256": digest(b"frozen rubric")},
        "input_sha256": subject_digest, "verdict": "pass",
    }))
    evidence = [{"path": path.name, "kind": "immutable", "sha256": digest(path.read_bytes())}]
    check = {"name": "saved model judgment", "requirement": "informational", "check": "external_result",
             "params": {"path": path.name, "oracle_kind": "model", "allow_judgment": True,
                        "evaluator_id": "rubric-judge", "evaluator_version": "1", "input_sha256": subject_digest}}
    run, data = d.run([file_case("direct control"), check], "--output-dir", "out",
                      *identity(d, evidence), acceptance={"mode": "strict"})
    assert run.returncode == 0 and data["test_results"][1]["details"]["oracle_kind"] == "model"
    check["requirement"] = "mandatory"
    run, data = d.run([file_case("direct control"), check], "--output-dir", "required",
                      *identity(d, evidence), acceptance={"mode": "strict"})
    assert run.returncode == 2 and data["outcomes"]["invalid_input"] == 1

def coherent_report_publication(d):
    run, _ = d.run([file_case("present")], "--output-dir", "out", "--artifact-checksums")
    assert run.returncode == 0
    (d.cwd / "present").unlink()
    run = d.cli("report", str(d.path), "--rerun", "--output-dir", "out", "--artifact-checksums", "--json")
    assert run.returncode == 0
    report = json.loads(run.stdout)["data"]["results"]["data"]
    saved = json.loads(d.read("last_run.json"))["data"]
    receipt = json.loads(d.read("eval-receipt.json"))
    projected = json.loads(d.read("evaluation-result.json"))
    assert report["run_id"] == saved["run_id"] == receipt["run_id"] == projected["subject"]["run_id"]
    assert report["gate"]["verdict"] == saved["gate"]["verdict"] == receipt["gate"]["verdict"] == projected["verdict"] == "fail"
    assert d.cli("verify-receipt", "out/eval-receipt.json").returncode == 0
    assert d.cli("verify-manifest", "--output-dir", "out", "--json").returncode == 0

def safe_report_cache(d):
    run, _ = d.run([file_case("present")], "--output-dir", "out", setup="touch observer")
    assert run.returncode == 0
    marker = d.cwd / "observer"
    marker.unlink()
    args = ("report", str(d.path), "--output-dir", "out", "--incremental", "--json")
    assert d.cli(*args).returncode == 0
    rendered = d.output / "eval-report.md"
    expected = rendered.read_bytes()
    rendered.write_text("unrelated old report\n")
    second = d.cli(*args)
    assert second.returncode == 0 and rendered.read_bytes() == expected
    assert not json.loads(second.stdout)["data"]["report_incremental_cache_hit"]
    saved = d.output / "last_run.json"
    saved.write_text(saved.read_text() + "\n")
    assert d.cli(*args).returncode != 0 and not marker.exists()
    saved.write_text("not JSON")
    assert d.cli(*args).returncode != 0 and not marker.exists()
    blocked = d.cli("run", str(d.path), "--output-dir", "out", "--summary-channel-path", "out/./last_run.json", "--json")
    assert blocked.returncode == 2 and not marker.exists()

def manifest_completeness(d):
    run, _ = d.run([file_case("present")], "--output-dir", "out", "--artifact-checksums")
    assert run.returncode == 0
    original = json.loads(d.read("artifact-manifest.json"))
    path = d.output / "altered.json"
    entries = original["checksums"]["entries"]
    for changed in ([None] * len(entries), entries[:-1], entries[:-1] + [entries[0]]):
        document = {**original, "checksums": {**original["checksums"], "entries": changed}}
        path.write_text(json.dumps(document))
        check = d.cli("verify-manifest", "--manifest", str(path), "--json")
        assert check.returncode == 1 and json.loads(check.stdout)["ok"] is False

def frozen_cli_trials(d):
    replacement = {"name": "next run", "tests": [file_case("missing", False)]}
    (d.cwd / "replacement.json").write_text(json.dumps(replacement))
    run, data = d.run([file_case("original")], "--output-dir", "out", "--repeat", "2",
                      setup="cp replacement.json suite.json", parallel_workers=4)
    assert run.returncode == 0 and data["trial_summary"]["passed"] == 2
    assert {trial["definition_sha256"] for trial in data["trials"]} == {data["definition_sha256"]}
    assert [row["name"] for row in data["test_results"]] == ["original", "original"]
    assert json.loads(d.path.read_text()) == replacement
    assert d.cli("verify-receipt", "out/eval-receipt.json").returncode == 0
    run, data = d.run([file_case("parallel")], "--output-dir", "next", parallel_workers=4)
    assert run.returncode == 0 and data["parallel_workers"] == 4

def receipt_semantics(d):
    run, _ = d.run([file_case("present")], "--output-dir", "out")
    assert run.returncode == 0
    saved = json.loads(d.read("last_run.json"))
    receipt = json.loads(d.read("eval-receipt.json"))
    saved["data"]["gate"]["mode"] = "unsupported"
    receipt["gate"] = saved["data"]["gate"]
    encoded = json.dumps(saved).encode()
    receipt["result_sha256"] = digest(encoded)
    (d.output / "last_run.json").write_bytes(encoded)
    (d.output / "eval-receipt.json").write_text(json.dumps(receipt))
    check = d.cli("verify-receipt", "out/eval-receipt.json")
    assert check.returncode == 2 and json.loads(check.stdout)["ok"] is False

def dependency_order(d):
    checks = [file_case(f"independent {i}") for i in range(12)]
    outputs = [d.run(checks, "--dry-run", "--seed", seed) for seed in ("release", "release", "again")]
    assert all(run.returncode == 0 for run, _ in outputs)
    orders = [plan["test_names"] for _, plan in outputs]
    assert orders[0] == orders[1] and orders[0] != orders[2]
    checks = [file_case("dependent", depends_on=["prerequisite"]), file_case("prerequisite")]
    for flags in [(), ("--seed", "release")]:
        run, plan = d.run(checks, "--dry-run", *flags)
        assert run.returncode == 0 and plan["test_names"] == ["prerequisite", "dependent"]
        run, data = d.run(checks, "--output-dir", "out", *flags)
        assert run.returncode == 0
        assert [(row["name"], row["outcome"]) for row in data["test_results"]] == [
            ("prerequisite", "passed"), ("dependent", "passed")]
    for bad in [[file_case("a", depends_on=["missing"])],
                [file_case("a", depends_on=["b"]), file_case("b", depends_on=["a"])]]:
        run, _ = d.run(bad, "--output-dir", "out", setup="touch marker")
        assert run.returncode == 2 and not (d.cwd / "marker").exists()

def retry_suite_binding(d):
    run, _ = d.run([file_case("shared", False), file_case("other")], "--output-dir", "out")
    assert run.returncode == 1
    d.path.write_text(json.dumps({"name": "independent suite", "setup": "touch marker",
                                  "tests": [file_case("shared"), file_case("new required", False)]}))
    run = d.cli("run", str(d.path), "--output-dir", "out", "--only-failed", "--json")
    assert run.returncode == 2 and not (d.cwd / "marker").exists()
    (d.output / "last_failures.json").write_text('["other"]')
    run, data = d.run([file_case("shared"), file_case("other")], "--output-dir", "out", "--only-failed")
    assert run.returncode == 0
    assert {row["name"]: row["outcome"] for row in data["test_results"]} == {"shared": "passed", "other": "skipped"}

def cohort_projection(d):
    run, data = d.run([file_case("selected", skip=True)], "--output-dir", "out", "--repeat", "2")
    assert run.returncode == 2 and data["execution_errors"] == 0
    assert json.loads(d.read("evaluation-result.json"))["evaluation_status"] == "blocked"
    run, data = d.run([file_case("control")], "--output-dir", "changed", "--repeat", "2",
                      *identity(d), setup="if test -f started; then printf changed > present; else touch started; fi")
    assert run.returncode == 2 and data["evidence_verified"] is False
    assert [trial["evidence_verified"] for trial in data["trials"]] == [True, False]

def watch_resume(d):
    def suite(name, exists, setup=""):
        return json.dumps({"name": name, "setup": setup, "tests": [file_case("control", exists)]})
    d.path.write_text(suite("initial", True))
    (d.cwd / "next.json").write_text(suite("recovered", True))
    cmd = [d.runtime, "run", str(d.source / "main.kujo"), "watch", "--config", str(d.path),
           "--output-dir", "out", "--summary-only", "--poll-ms", "80", "--max-loops", "20"]
    with subprocess.Popen(cmd, cwd=d.cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:
        try:
            assert process.stdout.readline().startswith("Watching ")
            pending = d.cwd / "replacement.json"
            pending.write_text(suite("fails first", False, "cp next.json suite.json"))
            pending.replace(d.path)
            out, err = process.communicate(timeout=15)
            assert process.returncode == 0, (out, err)
            assert json.loads(d.read("last_run.json"))["data"]["suite_name"] == "recovered"
            assert [entry["gate"]["verdict"] for entry in json.loads(d.read("history.json"))] == ["fail", "pass"]
        finally:
            if process.poll() is None:
                process.kill()

def baseline_archive_integrity(d):
    d.run([file_case("first")], "--output-dir", "out")
    first = d.cli("baseline", "out/last_run.json", "baseline.json")
    assert first.returncode == 0
    baseline_file = d.cwd / "baseline.json"
    original = baseline_file.read_bytes()
    prior = digest(original)
    archived = d.cwd / f"baseline.json.{prior}"
    archived.write_text("unrelated archive bytes")
    d.run([file_case("second")], "--output-dir", "out")
    args = ("baseline", "out/last_run.json", "baseline.json", "--previous-sha256", prior)
    assert d.cli(*args).returncode == 2
    assert baseline_file.read_bytes() == original
    assert archived.read_text() == "unrelated archive bytes"
    archived.write_bytes(original)
    assert d.cli(*args).returncode == 0
    assert archived.read_bytes() == original

def reject_non_run_inputs(d):
    d.run([file_case("first")], "--output-dir", "out", "--artifact-checksums")
    source = "out/last_run.json"
    (d.cwd / "selected.json").symlink_to(source)
    assert d.cli("compare", source, "selected.json").returncode == 0
    for artifact in ("out/artifact-manifest.json", "out/evaluation-result.json"):
        assert d.cli("compare", source, artifact).returncode == 2
    broken = json.loads(d.read("last_run.json"))
    broken["data"]["test_results"] = [None]
    (d.cwd / "broken.json").write_text(json.dumps(broken))
    assert d.cli("compare", source, "broken.json").returncode == 2
    assert d.cli("baseline", "broken.json", "baseline.json").returncode == 2
    broken = json.loads(d.read("last_run.json"))
    broken["data"]["test_results"][0]["outcome"] = "not-a-result"
    (d.cwd / "broken.json").write_text(json.dumps(broken))
    assert d.cli("compare", source, "broken.json").returncode == 2
    broken = json.loads(d.read("last_run.json"))
    broken["data"]["comparison_context"] = "not-an-object"
    (d.cwd / "broken.json").write_text(json.dumps(broken))
    assert d.cli("compare", "broken.json", source).returncode == 2
    legacy = {"suite_name": "legacy", "passed": 1, "failed": 0, "total": 1}
    (d.cwd / "legacy.json").write_text(json.dumps(legacy))
    result = d.cli("compare", source, "legacy.json")
    assert result.returncode == 0 and json.loads(result.stdout)["data"]["eligibility"] == "legacy_unverified"
    legacy["trial_summary"] = {"not_executed": None}
    (d.cwd / "legacy.json").write_text(json.dumps(legacy))
    result = d.cli("compare", source, "legacy.json")
    assert result.returncode == 0 and json.loads(result.stdout)["data"]["eligibility"] == "legacy_unverified"

def compare_execution_controls(d):
    config = [file_case("A"), file_case("B")]
    d.run(config, "--output-dir", "before", "--seed", "first")
    (d.cwd / "present").unlink()
    d.run(config, "--output-dir", "after", "--seed", "second")
    result = d.cli("compare", "before/last_run.json", "after/last_run.json")
    comparison = json.loads(result.stdout)["data"]
    assert comparison["eligibility"] == "partially_comparable" and comparison["regression"] is False
    d.run(config, "--output-dir", "matching", "--seed", "first")
    result = d.cli("compare", "before/last_run.json", "matching/last_run.json")
    assert json.loads(result.stdout)["data"]["regression"] is True

def retry_case_identity(d):
    run, _ = d.run([file_case("old display name", False, id="fixed-key")], "--output-dir", "out")
    assert run.returncode == 1
    checks = [file_case("renamed", id="fixed-key"), file_case("old display name", False, id="different-key")]
    run, data = d.run(checks, "--output-dir", "out", "--only-failed")
    assert run.returncode == 0
    assert {item["id"]: item["outcome"] for item in data["test_results"]} == {
        "fixed-key": "passed", "different-key": "skipped"}
    previous = d.read("last_run.json")
    run, plan = d.run(checks, "--output-dir", "out", "--only-failed", "--dry-run")
    assert run.returncode == 0 and plan["test_names"] == [] and plan["test_count"] == 0
    assert d.read("last_run.json") == previous


def junit_character_roundtrip(d):
    name = "jalapeño 世界 😀 & < > \" '\t\n\r"
    run, data = d.run([file_case("case " + name + "\x0b\ufffe", False)],
                      "--output-dir", "out", "--format=junit", name="suite " + name + "end")
    assert run.returncode == 1 and data["test_results"][0]["outcome"] == "failed"
    report = ElementTree.fromstring(d.read("eval-report.xml"))
    assert report.attrib["name"] == "suite " + name + "end"
    case = report.find("testcase")
    assert case.attrib["name"] == "case " + name + "\ufffd\ufffd"
    assert case.find("failure") is not None

def tap_case_labels(d):
    checks = [file_case("hash # TODO review\nsecond line", False),
              file_case("open # SKIP note", skip=True)]
    run, data = d.run(checks, "--output-dir", "out", "--format=tap")
    assert run.returncode == 1 and data["failed"] == data["skipped"] == 1
    lines = d.read("eval-report.tap").splitlines()
    assert lines[0] == "1..2"
    rows = [line for line in lines if re.match(r"^(?:not )?ok ", line)]
    assert len(rows) == 2 and rows[0].startswith("not ok 1 - ")
    assert "#" not in rows[0] and "TODO review second line" in rows[0]
    assert rows[1].count("#") == 1 and rows[1].endswith(" # SKIP skipped")

def interchange_missing_case_evidence(d):
    d.output.mkdir()
    legacy = {"ok": True, "error": "", "data": {
        "suite_name": "aggregate", "total": 2, "passed": 2, "failed": 0, "skipped": 0,
        "test_results": [{"name": "retained", "passed": True}]}}
    original = json.dumps(legacy)
    (d.output / "last_run.json").write_text(original)
    for fmt in ("tap", "junit"):
        report = d.cli("report", "--output-dir", "out", "--format", fmt, "--json")
        assert report.returncode == 0, report.stdout
    tap = d.read("eval-report.tap").splitlines()
    rows = [line for line in tap if re.match(r"^(?:not )?ok ", line)]
    assert tap[0] == "1..2" and len(rows) == 2
    assert rows[1].startswith("not ok 2") and "case evidence" in rows[1]
    xml = ElementTree.fromstring(d.read("eval-report.xml"))
    assert xml.attrib["tests"] == "2" and xml.attrib["errors"] == "1"
    assert xml.find("testcase/error") is not None
    assert "case evidence" in xml.find("testcase/error").attrib["message"]
    assert d.read("last_run.json") == original

def interchange_preserves_failed_acceptance_gate(d):
    d.output.mkdir()
    saved = {"ok": True, "error": "", "data": {
        "suite_name": "cohort", "total": 1, "passed": 1, "failed": 0, "skipped": 0,
        "gate": {"verdict": "fail", "reason": "one or more trials failed"},
        "test_results": [{"name": "last trial", "outcome": "passed", "passed": True}]}}
    (d.output / "last_run.json").write_text(json.dumps(saved))
    for fmt in ("tap", "junit"):
        result = d.cli("report", "--output-dir", "out", "--format", fmt, "--json")
        assert result.returncode == 0, result.stdout
    tap = d.read("eval-report.tap").splitlines()
    assert tap[:2] == ["1..2", "ok 1 - last trial"]
    assert tap[2].startswith("not ok 2 - Eval acceptance gate")
    xml = ElementTree.fromstring(d.read("eval-report.xml"))
    assert xml.attrib["tests"] == "2" and xml.attrib["errors"] == "1"
    assert xml.find("testcase[@name='Eval acceptance gate']/error") is not None

def markdown_table_boundaries(d):
    check = file_case("verify | record\nsecond line", False)
    run, data = d.run([check], "--output-dir", "out", name="suite | café\r\nnext line")
    assert run.returncode == 1 and data["test_results"][0]["name"] == check["name"]
    report = d.read("eval-report.md").splitlines()
    assert report[0] == "# Eval Report: suite | café next line"
    suite_row = next(line for line in report if line.startswith("| Suite | "))
    case_row = next(line for line in report if line.startswith("| 1 | "))
    assert r"suite \| café next line" in suite_row
    assert r"verify \| record second line" in case_row
    assert len(re.split(r"(?<!\\)\|", case_row)) == 7

def html_escaped_case_details(d):
    name = 'café 字 & < > "'
    run, _ = d.run([file_case(name, False), file_case("excluded", skip=True)],
                   "--output-dir", "out", "--format", "html")
    assert run.returncode == 1
    html = d.read("eval-report.html")
    escaped = "café 字 &amp; &lt; &gt; &quot;"
    assert f"<td>{escaped}</td>" in html
    assert f"<summary>Failure details for: {escaped}</summary>" in html
    assert html.count("<details>") == 1 and html.count('class="status-icon"') == 2

def report_format_validation(d):
    d.path.write_text(json.dumps({"name": "format", "setup": "touch observer", "tests": [file_case("pass")]}))
    for args in (("run", "--format", "unknown"), ("report", "--rerun", "--format="),
                 ("report", "--format")):
        verb, *flags = args
        bad = d.cli(verb, str(d.path), "--output-dir", "out", "--json", *flags)
        assert bad.returncode == 2 and "--format" in json.loads(bad.stdout)["error"]
        assert not (d.cwd / "observer").exists() and not d.output.exists()
    good = d.cli("run", str(d.path), "--output-dir", "out", "--format=tap")
    assert good.returncode == 0 and (d.cwd / "observer").exists()

def clean_machine_report_stdout(d):
    d.path.write_text(json.dumps({"name": "machine output", "tests": [file_case("case")]}))
    for fmt, extension in (("junit", "xml"), ("tap", "tap"), ("ndjson", "ndjson")):
        options = (str(d.path), "--output-dir", "out", "--format", fmt)
        for args in (("run", *options), ("report", *options), ("report", *options, "--rerun")):
            completed = d.cli(*args)
            assert completed.returncode == 0, (fmt, args[0], completed.stderr)
            assert completed.stdout == d.read("eval-report." + extension), (fmt, args[0], "--rerun" in args)

def incremental_renderer_version(d):
    run, _ = d.run([file_case("pass")], "--output-dir", "out")
    assert run.returncode == 0
    args = ("report", str(d.path), "--output-dir", "out", "--incremental", "--json")
    assert d.cli(*args).returncode == 0
    report = d.output / "eval-report.md"
    expected = report.read_bytes()
    cache = d.output / "eval-report.md.cache.json"
    metadata = json.loads(cache.read_text())
    metadata.pop("renderer_version", None)
    obsolete = b"previous renderer bytes\n"
    report.write_bytes(obsolete)
    metadata["report_sha256"] = digest(obsolete)
    cache.write_text(json.dumps(metadata))
    miss = d.cli(*args)
    assert miss.returncode == 0 and report.read_bytes() == expected
    assert not json.loads(miss.stdout)["data"]["report_incremental_cache_hit"]
    hit = d.cli(*args)
    assert hit.returncode == 0 and json.loads(hit.stdout)["data"]["report_incremental_cache_hit"]

def cached_receipt_binding(d):
    run, _ = d.run([file_case("bad", False)], "--output-dir", "out")
    assert run.returncode == 1
    path = d.output / "eval-receipt.json"
    receipt = json.loads(path.read_text())
    receipt["run_id"] = "another-run"
    path.write_text(json.dumps(receipt))
    d.path.write_text(json.dumps({"name": "qualification", "setup": "touch marker",
                                 "tests": [file_case("bad", False)]}))
    for action, flags in (("report", ()), ("run", ("--only-failed",))):
        process = d.cli(action, str(d.path), "--output-dir", "out", "--json", *flags)
        assert process.returncode == (1 if action == "report" else 2)
        assert "identities or verdict disagree" in json.loads(process.stdout)["error"]
        assert not (d.cwd / "marker").exists()

def receipt_aggregate_consistency(d):
    run, _ = d.run([file_case("pass"), file_case("skip", skip=True)], "--output-dir", "out")
    assert run.returncode == 0
    saved = json.loads(d.read("last_run.json"))
    receipt = json.loads(d.read("eval-receipt.json"))
    saved["data"]["passed"] = 2
    encoded = json.dumps(saved).encode()
    receipt["result_sha256"] = digest(encoded)
    (d.output / "last_run.json").write_bytes(encoded)
    (d.output / "eval-receipt.json").write_text(json.dumps(receipt))
    check = d.cli("verify-receipt", "out/eval-receipt.json")
    assert check.returncode == 2 and "aggregates" in json.loads(check.stdout)["error"]

def rewrite_bound_result(d, saved, receipt):
    encoded = json.dumps(saved).encode()
    (d.output / "last_run.json").write_bytes(encoded)
    (d.output / "eval-receipt.json").write_text(json.dumps(
        {**receipt, "result_sha256": digest(encoded)}))
    return d.cli("verify-receipt", "out/eval-receipt.json")

def receipt_cohort_consistency(d):
    # A real failed cohort should verify. A conflicting redundant projection should fail.
    run, _ = d.run([file_case("failure", False)], "--output-dir", "out", "--repeat", "2")
    assert run.returncode == 1
    receipt = json.loads(d.read("eval-receipt.json"))
    assert d.cli("verify-receipt", "out/eval-receipt.json").returncode == 0
    original = d.read("last_run.json")
    saved = json.loads(original)
    saved["data"]["trials"][0]["test_results"][0]["message"] = "conflicting observation"
    check = rewrite_bound_result(d, saved, receipt)
    assert check.returncode == 2, check.stdout
    saved = json.loads(original)
    saved["data"]["trial_summary"]["failed"] = 0
    check = rewrite_bound_result(d, saved, receipt)
    assert check.returncode == 2, check.stdout
    saved = json.loads(original)
    saved["data"]["trials"][0]["identity"] = {"subject": {"id": "different-subject"}}
    check = rewrite_bound_result(d, saved, receipt)
    assert check.returncode == 2, check.stdout
    saved = json.loads(original)
    saved["data"]["trials"][0]["duration_ms"] += 10
    check = rewrite_bound_result(d, saved, receipt)
    assert check.returncode == 2, check.stdout
    saved = json.loads(original)
    saved["data"]["gate"]["verdict"] = "inconclusive"
    check = rewrite_bound_result(d, saved, {**receipt, "gate": saved["data"]["gate"]})
    assert check.returncode == 2, check.stdout

def receipt_attempt_consistency(d):
    case = command_case("retry", "test -f marker || (touch marker && false)", retry=1)
    run, data = d.run([case], "--output-dir", "out")
    assert run.returncode == 0 and data["test_results"][0]["recovered_after_retry"]
    receipt = json.loads(d.read("eval-receipt.json"))
    assert d.cli("verify-receipt", "out/eval-receipt.json").returncode == 0
    original = d.read("last_run.json")
    saved = json.loads(original)
    saved["data"]["test_results"][0]["attempts"].pop()
    check = rewrite_bound_result(d, saved, receipt)
    assert check.returncode == 2, check.stdout
    saved = json.loads(original)
    saved["data"]["test_results"][0]["recovered_after_retry"] = False
    check = rewrite_bound_result(d, saved, receipt)
    assert check.returncode == 2, check.stdout
    restored = json.loads(original)
    resources = {**receipt["resources"], "input_tokens": 17}
    check = rewrite_bound_result(d, restored, {**receipt, "resources": resources})
    assert check.returncode == 2, check.stdout

def directory_tree_evidence(d):
    check = {"name": "tree", "check": "directory_diff", "params": {"dir_a": "a", "dir_b": "b"}}
    for tree in ("a", "b"):
        nested = d.cwd / tree / "nested"
        nested.mkdir(parents=True)
        (nested / "artifact").write_bytes(b"\x00\xfe\x03")
    run, _ = d.run([check], "--output-dir", "out")
    assert run.returncode == 0
    (d.cwd / "b/nested/artifact").write_bytes(b"\x00\xff\x03")
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 1 and data["test_results"][0]["details"]["different"] == ["nested/artifact"]
    (d.cwd / "b/nested/empty").mkdir()
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 1 and data["test_results"][0]["details"]["only_in_b"] == ["nested/empty"]
    (d.cwd / "b/alias").symlink_to("nested")
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 2 and data["outcomes"]["evaluator_error"] == 1

def directory_file_count(d):
    (d.cwd / "fixture/child").mkdir(parents=True)
    check = {"name": "files", "check": "directory_contains", "params": {"dir": "fixture"}}
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 1 and data["test_results"][0]["details"]["matched"] == 0
    (d.cwd / "fixture/data").touch()
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 0 and data["test_results"][0]["details"]["matched"] == 1
    check["params"]["min_files"] = -1
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 2 and data["outcomes"]["invalid_input"] == 1


def directory_change_expectations(d):
    for root in ("before", "after"):
        (d.cwd / root / "nested").mkdir(parents=True)
        (d.cwd / root / "untouched").write_bytes(b"same")
    (d.cwd / "before/removed").touch()
    (d.cwd / "after/added").mkdir()
    (d.cwd / "after/added/file").touch()
    (d.cwd / "before/nested/binary").write_bytes(b"\x00\xff")
    (d.cwd / "after/nested/binary").write_bytes(b"\x00\xfe")
    expected = {"added": ["added/file", "added"], "removed": ["removed"], "modified": ["nested/binary"]}
    case = {"name": "expected edits", "check": "directory_diff", "params": {
        "dir_a": "before", "dir_b": "after", "expected_changes": expected}}
    run, data = d.run([case], "--output-dir", "out")
    assert run.returncode == 0
    details = data["test_results"][0]["details"]
    assert details["only_in_a"] == ["removed"] and details["only_in_b"] == ["added", "added/file"]
    assert details["different"] == ["nested/binary"]
    (d.cwd / "after/untouched").write_text("unexpected")
    run, data = d.run([case], "--output-dir", "out")
    assert run.returncode == 1 and data["test_results"][0]["outcome"] == "failed"
    assert data["test_results"][0]["details"]["unexpected_changes"]["modified"] == ["untouched"]
    (d.cwd / "after/added/file").unlink()
    run, data = d.run([case], "--output-dir", "out")
    assert data["test_results"][0]["details"]["missing_changes"]["added"] == ["added/file"]
    for malformed in ({"add": []}, {"added": ["../missing"]}, {"added": "added"}, {"modified": [""]},
                      {"added": ["same"], "removed": ["same"]}, None):
        case["params"]["expected_changes"] = malformed
        run, data = d.run([case], "--output-dir", "out")
        assert run.returncode == 2 and data["outcomes"]["invalid_input"] == 1
        lint = d.cli("lint", str(d.path), "--json")
        assert lint.returncode == 1 and "expected_changes" in lint.stdout


def directory_pattern_is_literal(d):
    folder = d.cwd / "names"
    folder.mkdir()
    (folder / "signal").touch()
    check = {"name": "literal match", "check": "directory_contains", "params": {"dir": "names", "pattern": " signal "}}
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 1 and data["test_results"][0]["details"]["matched"] == 0
    (folder / "é signal present").touch()
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 0 and data["test_results"][0]["details"]["matched"] == 1
    check["params"]["pattern"] = False
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 2 and data["outcomes"]["invalid_input"] == 1


def artifact_inspection_json(d):
    (d.cwd / "left.bin").write_bytes(b"\xff\x00")
    (d.cwd / "right.bin").write_bytes(b"\x00\xff")
    for target, expected_exit, outcome in (("left.bin", 0, "identical"), ("right.bin", 1, "different"),
                                           ("absent", 2, "evaluator_error")):
        run = d.cli("diff", "left.bin", target, "--json")
        payload = json.loads(run.stdout)
        assert run.returncode == expected_exit and payload["data"]["outcome"] == outcome
        assert payload["ok"] == (expected_exit != 2)
        if expected_exit != 2:
            assert payload["data"]["left"]["bytes"] == 2
            assert payload["data"]["left"]["sha256"] == digest(b"\xff\x00")
    assert d.cli("diff", "left.bin", "--json").returncode == 2
    folder = d.cwd / "snapshots"
    folder.mkdir()
    (folder / "z.snap").touch()
    (folder / "a.snap").touch()
    (folder / "skip.txt").touch()
    run = d.cli("snapshots", "--json")
    assert run.returncode == 0 and json.loads(run.stdout)["data"] == {"snapshots": ["a.snap", "z.snap"], "count": 2}
    run = d.cli("snapshots", "--snapshot-dir", "missing", "--json")
    assert run.returncode == 1 and json.loads(run.stdout)["ok"] is False

def json_numeric_type_evidence(d):
    samples = [(4.5, "int", 1), (4, "float", 1), (4.5, "number", 0),
               (4, "int", 0), (4.5, "float", 0)]
    for expected, kind, status in samples:
        body = json.dumps({"values": [expected]})
        case = {"name": "numeric shape", "check": "json_value_equals", "params": {
            "json": body, "json_path": "values[0]", "expected": expected, "expected_type": kind}}
        run, _ = d.run([case], "--output-dir", "out")
        assert run.returncode == status, (kind, expected, run.stdout)
    case["params"].update(expected_type="integer_typo")
    run, data = d.run([case], "--output-dir", "out")
    assert run.returncode == 2 and data["outcomes"]["invalid_input"] == 1

def json_oracle_definition_evidence(d):
    case = {"name": "literal JSON", "check": "json_value_equals", "params": {
        "json": '{"items":[{"flag":true,"empty":""}]}', "json_path": "items[0].flag", "expected": "true"}}
    run, _ = d.run([case], "--output-dir", "out")
    assert run.returncode == 1, run.stdout
    case["check"] = "command_stdout_json_path_equals"
    case["params"].update(command="touch observed", json_path="items[0]flag", expected=True)
    run, data = d.run([case], "--output-dir", "out")
    assert run.returncode == 2 and data["outcomes"]["invalid_input"] == 1
    assert not (d.cwd / "observed").exists()
    case["check"] = "json_value_equals"
    case["params"].update(json_path="items[0].empty")
    del case["params"]["expected"]
    run, data = d.run([case], "--output-dir", "out")
    assert run.returncode == 2 and data["outcomes"]["invalid_input"] == 1
    lint = d.cli("lint", str(d.path), "--json")
    assert lint.returncode != 0 and "explicit expected" in lint.stdout
    case["params"].update(json="[[null]]", json_path="[0][0]", expected=None, expected_type="null")
    run, _ = d.run([case], "--output-dir", "out")
    assert run.returncode == 0, run.stdout

def cached_machine_summary(d):
    run, _ = d.run([file_case("pass"), file_case("skip", skip=True)],
                   "--output-dir", "out", "--repeat", "2")
    assert run.returncode == 0
    original = json.loads(d.read("cli-summary.json"))
    report = d.cli("report", "--output-dir", "out", "--json")
    assert report.returncode == 0
    cached = json.loads(d.read("cli-summary.json"))
    for field in ("outcomes", "trial_summary", "exit_code", "coverage", "gate",
                  "pass_rate", "executed_pass_rate", "receipt_path", "last_run_path"):
        assert field in cached and cached[field] == original[field], field
    assert cached["from_cache"]

def cached_report_manifest_integrity(d):
    run, _ = d.run([file_case("pass")], "--output-dir", "out", "--artifact-checksums")
    assert run.returncode == 0
    args = ("report", "--output-dir", str(d.output), "--json")
    report = d.cli(*args)
    assert report.returncode == 0
    manifest = d.output / "artifact-manifest.json"
    expected = manifest.read_bytes()
    assert json.loads(expected)["checksums"]["algorithm"] == "sha256"
    assert d.cli("verify-manifest", "--output-dir", "out", "--json").returncode == 0
    borrowed = d.output / "history.json"
    original = borrowed.read_bytes()
    borrowed.write_bytes(original + b" ")
    report = d.cli(*args, "--artifact-checksums")
    assert report.returncode == 1 and json.loads(report.stdout)["ok"] is False
    assert manifest.read_bytes() == expected
    borrowed.unlink()
    missing = d.cli(*args)
    assert missing.returncode == 1 and manifest.read_bytes() == expected
    borrowed.write_bytes(original)
    assert d.cli(*args).returncode == 0

def compact_execution_rate(d):
    d.path.write_text(json.dumps({"name": "selection", "tests": [file_case("present")]}))
    args = ("run", str(d.path), "--output-dir", "out", "--summary-only")
    process = d.cli(*args, "--filter", "absent")
    assert process.returncode == 2
    assert "pass_rate_planned=0% | pass_rate_executed=n/a |" in process.stdout
    assert d.summary()["pass_rate"] == 0 and d.summary()["executed_pass_rate"] is None
    complete = d.cli(*args)
    assert complete.returncode == 0 and "pass_rate_executed=100% |" in complete.stdout

def snapshot_case(**params):
    return {"name": "snapshot probe", "check": "snapshot_matches", "params": {
        "name": "oracle", "snapshot_dir": "snapshots", **params}}

def snapshot_literal_bytes(d):
    directory = d.cwd / "snapshots"
    directory.mkdir()
    oracle = directory / "oracle.snap"
    for content in ("  exact spacing \t\n", "", " \t\n"):
        oracle.write_bytes(content.encode())
        run, data = d.run([snapshot_case(content=content)], "--output-dir", "out")
        assert run.returncode == 0 and data["test_results"][0]["outcome"] == "passed"
    oracle.write_bytes(b"exact")
    run, data = d.run([snapshot_case(content=" exact ")], "--output-dir", "out")
    assert run.returncode == 1 and data["test_results"][0]["outcome"] == "failed"

def snapshot_requires_successful_producer(d):
    directory = d.cwd / "snapshots"
    directory.mkdir()
    oracle = directory / "oracle.snap"
    oracle.write_bytes(b"expected")
    for check in (snapshot_case(command="printf expected; exit 7"),
                  snapshot_case(command="printf different; exit 7", update="true")):
        run, data = d.run([check], "--output-dir", "out")
        row = data["test_results"][0]
        assert run.returncode == 1 and row["outcome"] == "failed"
        assert row["details"]["exit_code"] == 7 and oracle.read_bytes() == b"expected"
    run, data = d.run([snapshot_case(command="printf expected")], "--output-dir", "out")
    assert run.returncode == 0 and data["test_results"][0]["outcome"] == "passed"

def strict_snapshot_update_modes(d):
    directory = d.cwd / "snapshots"
    directory.mkdir()
    oracle = directory / "oracle.snap"
    oracle.write_bytes(b"original")
    strict = identity(d)
    for index, (params, flags) in enumerate([
        ({"update": "1"}, ()), ({"update": " true "}, ()), ({"update": True}, ()), ({}, ("--update-snapshots",))
    ]):
        run, data = d.run([snapshot_case(content="replacement", **params)], "--output-dir", f"strict-{index}",
                          *strict, *flags, acceptance={"mode": "strict"})
        assert run.returncode == 2 and data["test_results"][0]["outcome"] == "invalid_input"
        assert oracle.read_bytes() == b"original"
    run, _ = d.run([snapshot_case(content="replacement", update="1")], "--output-dir", "standard")
    assert run.returncode == 0 and oracle.read_bytes() == b"replacement"

def snapshot_empty_line_diff(d):
    directory = d.cwd / "snapshots"
    directory.mkdir()
    oracle = directory / "oracle.snap"
    for expected, actual, marker in (("line", "line\n", "+ \n"), ("line\n", "line", "- \n")):
        oracle.write_bytes(expected.encode())
        run, data = d.run([snapshot_case(command="printf 'line\\n'" if actual.endswith("\n") else "printf line")],
                          "--output-dir", "out")
        assert run.returncode == 1
        delta = data["test_results"][0]["details"]["diff"]
        assert delta == "--- expected\n+++ actual\n  line\n" + marker

def snapshot_missing_oracle(d):
    run, data = d.run([snapshot_case(content="observation")], "--output-dir", "out")
    row = data["test_results"][0]
    assert run.returncode == 2 and row["outcome"] == "evaluator_error"
    assert "No snapshot found" in row["message"]
    assert not (d.cwd / "snapshots/oracle.snap").exists()

def snapshot_update_rejects_name_aliases(d):
    directory = d.cwd / "snapshots"
    oracle = directory / "fixed_name.snap"
    checks = [snapshot_case(name="fixed name", content="first"), snapshot_case(name="fixed_name", content="second")]
    checks[0]["name"], checks[1]["name"] = "first case", "second case"
    checks[1]["params"]["snapshot_dir"] = "./snapshots/."
    for flag in (("--update-snapshots",), ("--update-snapshots", "--filter", "first"), ("--update-snapshots", "--dry-run")):
        run, _ = d.run(checks, "--output-dir", "out", *flag, setup="touch setup-ran")
        assert run.returncode == 2 and "fixed_name.snap" in json.loads(run.stdout)["error"]
        assert not directory.exists() and not (d.cwd / "setup-ran").exists()

    directory.mkdir()
    oracle.write_text("second")
    checks[0]["params"]["update"] = True
    run, _ = d.run(checks, "--output-dir", "out")
    assert run.returncode == 2 and oracle.read_text() == "second"

    # A reader can deliberately share the exact logical name of a writer.
    checks[1]["params"].update(name="fixed name", content="first")
    run, data = d.run(checks, "--output-dir", "out")
    assert run.returncode == 0 and data["passed"] == 2 and oracle.read_text() == "first"
    checks[1]["params"].update(name="fixed_name", snapshot_dir="other", update=True)
    run, data = d.run(checks, "--output-dir", "out")
    assert run.returncode == 0 and data["passed"] == 2
    assert (d.cwd / "other/fixed_name.snap").read_text() == "first"

def history_view_modes_are_explicit(d):
    args = ("report", "--history", "--output-dir", "out")
    no_history = d.cli(*args, "--json")
    assert no_history.returncode == 0 and json.loads(no_history.stdout)["data"]["entries"] == []
    run, _ = d.run([file_case("present"), file_case("skipped", skip=True)], "--output-dir", "out")
    assert run.returncode == 0
    history_bytes = (d.output / "history.json").read_bytes()
    history = d.cli(*args, "--json")
    assert history.returncode == 0 and json.loads(history.stdout)["data"]["entries"] == json.loads(history_bytes)
    assert "Run History (1 entries)" in d.cli(*args).stdout
    for options in (("--rerun",), ("--dry-run",), ("--format", "tap"), ("--filter", "absent")):
        result = d.cli(*args, *options)
        assert result.returncode == 2 and f"--history cannot be used with {options[0]}" in json.loads(result.stdout)["error"]
    assert (d.output / "history.json").read_bytes() == history_bytes


def history_preview_reports_verdicts_and_recent_entries(d):
    checks = [file_case("passes")]
    assert d.run(checks, "--output-dir", "out", name="first")[0].returncode == 0
    assert d.run(checks, "--output-dir", "out", name="second", teardown="false")[0].returncode == 2
    args = ("report", "--history", "--output-dir", "out")
    history = (d.output / "history.json").read_bytes()
    rows = json.loads(history)
    assert rows[-1]["passed"] == rows[-1]["total"] == 1
    text = d.cli(*args)
    assert "second: 1/1 (100%) [inconclusive]" in text.stdout, text.stdout
    recent = d.cli(*args, "--last", "1", "--json")
    assert recent.returncode == 0
    assert json.loads(recent.stdout)["data"] == {"entries": rows[-1:], "total_entries": 2}
    for opts in (("report", "--last", "1"), ("run", "--last", "1"), (*args, "--last", "0")):
        rejected = d.cli(*opts)
        assert rejected.returncode == 2 and "--last" in json.loads(rejected.stdout)["error"]
    assert (d.output / "history.json").read_bytes() == history


def history_view_and_append_verify_retained_checksums(d):
    checks = [file_case("verification")]
    run, _ = d.run(checks, "--output-dir", "out", "--artifact-checksums")
    assert run.returncode == 0
    history_path = d.output / "history.json"
    original = history_path.read_bytes()
    manifest_path = d.output / "artifact-manifest.json"
    manifest = manifest_path.read_bytes()
    history_path.write_bytes(b"[]")
    read = d.cli("report", "--history", "--output-dir", "out", "--last", "1", "--json")
    assert read.returncode == 2 and "checksum" in json.loads(read.stdout)["error"].lower()
    attempted, _ = d.run(checks, "--output-dir", "out", setup="touch unexpected")
    assert attempted.returncode == 2 and not (d.cwd / "unexpected").exists()
    assert history_path.read_bytes() == b"[]" and manifest_path.read_bytes() == manifest
    history_path.unlink()
    assert d.cli("report", "--history", "--output-dir", "out", "--json").returncode == 2
    history_path.write_bytes(original)
    recovered, _ = d.run(checks, "--output-dir", "out")
    assert recovered.returncode == 0 and len(json.loads(history_path.read_bytes())) == 2
    assert json.loads(manifest_path.read_bytes())["checksums"]["algorithm"] == "sha256"
    assert d.cli("verify-manifest", "--output-dir", "out", "--json").returncode == 0


def file_line_count_preserves_records(d):
    path = d.cwd / "lines.txt"
    check = {"name": "count", "check": "file_line_count", "params": {"path": path.name}}
    for content in (b"", b"\r", b"\r\n", "é\n\n😀".encode(), b"\n" * 250_000):
        path.write_bytes(content)
        count = content.count(b"\n") + 1
        check["params"]["expected"] = count
        run, data = d.run([check], "--output-dir", "out")
        assert run.returncode == 0 and data["test_results"][0]["details"]["line_count"] == count
    check["params"]["expected"] = count - 1
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 1 and data["test_results"][0]["details"]["line_count"] == count

def snapshot_file_input(d):
    oracle = d.cwd / "snapshots"
    oracle.mkdir()
    content = "known artifact \t\n".encode()
    (oracle / "oracle.snap").write_bytes(content)
    folder = d.cwd / "artifacts"
    folder.mkdir()
    source = folder / "observed.txt"
    source.write_bytes(content)
    check = snapshot_case(path="./artifacts/observed.txt")
    run, data = d.run([check], "--output-dir", "out", allowed_paths=["./artifacts"])
    assert run.returncode == 0 and data["test_results"][0]["outcome"] == "passed"
    run, data = d.run([check], "--output-dir", "out", allowed_paths=["./different"])
    assert run.returncode == 2 and data["test_results"][0]["outcome"] == "invalid_input"
    (folder / "alias.txt").symlink_to(source.name)
    run, data = d.run([snapshot_case(path="artifacts/alias.txt")], "--output-dir", "out")
    assert run.returncode == 2 and data["test_results"][0]["outcome"] == "evaluator_error"
    source.unlink()
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 2 and data["test_results"][0]["outcome"] == "evaluator_error"

def process_case(check, command, **params):
    return {"name": check, "check": check, "params": {"command": command, **params}}

def command_unavailable_status(d):
    unavailable = d.cwd / "fixture-unlaunchable"
    unavailable.write_text("#!/bin/sh\nexit 0\n")
    unavailable.chmod(0o600)
    checks = [
        process_case("command_fails", "./fixture-unlaunchable"),
        process_case("exit_code_equals", "./fixture-unlaunchable", expected=126),
        process_case("output_does_not_contain", "./fixture-unlaunchable", expected="marker"),
        process_case("command_stdout_json_path_equals", "missing-qualification-program", json_path="value", expected=1),
        process_case("command_timing_less_than", "missing-qualification-program", max_ms=10000),
    ]
    run, data = d.run(checks, "--output-dir", "out")
    assert run.returncode == 2
    assert [row["outcome"] for row in data["test_results"]] == ["evaluator_error"] * 5
    assert [row["details"]["exit_code"] for row in data["test_results"]] == [126, 126, 126, 127, 127]

def command_timing_requires_success(d):
    run, data = d.run([process_case("command_timing_less_than", "exit 7", max_ms=10000)],
                      "--output-dir", "out")
    row = data["test_results"][0]
    assert run.returncode == 1 and row["outcome"] == "failed"
    assert row["details"]["exit_code"] == 7 and row["details"]["elapsed_ms"] >= 0
    controls = [process_case("command_fails", "exit 7"),
                process_case("output_contains", "printf expected; exit 7", expected="expected"),
                process_case("exit_code_equals", "exit 7", expected=7),
                process_case("command_timing_less_than", "exit 0", max_ms=10000)]
    run, data = d.run(controls, "--output-dir", "out")
    assert run.returncode == 0 and data["passed"] == 4

def command_truncated_stdout(d):
    producer = d.cwd / "producer.py"
    producer.write_text("import sys\nsys.stdout.buffer.write(b'a' * (10 * 1024 * 1024) + b'forbidden')\n")
    command = "python3 producer.py"
    run, data = d.run([process_case("output_does_not_contain", command, expected="forbidden"),
                       process_case("output_contains", command, expected="[TRUNCATED:")],
                      "--output-dir", "out")
    assert run.returncode == 2
    assert [row["outcome"] for row in data["test_results"]] == ["evaluator_error"] * 2
    assert all(row["details"]["stdout_truncated"] for row in data["test_results"])
    run, data = d.run([process_case("output_contains", "printf '[TRUNCATED:'", expected="[TRUNCATED:")],
                      "--output-dir", "out")
    assert run.returncode == 0 and data["passed"] == 1

def command_signal_state(d):
    script = d.cwd / "stop.py"
    script.write_text("import os, signal\nos.kill(os.getpid(), signal.SIGTERM)\n")
    run, data = d.run([process_case("command_stdout_json_path_equals", "exec python3 stop.py",
                                   json_path="value", expected=1)], "--output-dir", "out")
    row = data["test_results"][0]
    assert run.returncode == 2 and row["outcome"] == "cancelled"
    assert row["details"]["exit_code"] < 0
    run, data = d.run([file_case("blocked")], "--output-dir", "hook", setup="exec python3 stop.py")
    assert run.returncode == 2 and data["test_results"][0]["outcome"] == "blocked"
    assert data["lifecycle"][0]["outcome"] == "cancelled"

def command_length_limit_bytes(d):
    prefix = "printf '%s' '"
    suffix = "'"
    over_limit = prefix + "é" * 16384 + suffix
    run, data = d.run([process_case("command_succeeds", over_limit)], "--output-dir", "out")
    assert run.returncode == 2 and data["test_results"][0]["outcome"] == "invalid_input"
    inside = prefix + "é" * ((32768 - len(prefix) - len(suffix)) // 2) + suffix
    assert len(inside.encode()) <= 32768
    run, data = d.run([process_case("command_succeeds", inside)], "--output-dir", "out")
    assert run.returncode == 0 and data["test_results"][0]["outcome"] == "passed"


def command_policy_token_whitespace(d):
    checks = [
        {"name": "same sequence", "check": "output_contains",
         "params": {"command": "printf \t '%s' pépin", "expected": "pépin",
                    "allowed_command_patterns": ["PRINTF\n'%s'\r pépin"]}},
        {"name": "ASCII separators", "check": "command_succeeds",
         "params": {"command": "printf '%s' x\t y", "blocked_arg_patterns": ["x  y"]}},
        {"name": "Unicode is literal", "check": "command_succeeds",
         "params": {"command": "printf '%s' 'déjà\u00a0vu'",
                    "allowed_command_patterns": ["'déjà vu'"]}},
    ]
    run, data = d.run(checks, "--output-dir", "out", command_pattern_match_mode="token")
    assert run.returncode == 2
    assert [r["outcome"] for r in data["test_results"]] == ["passed", "invalid_input", "invalid_input"]


def file_byte_thresholds(d):
    (d.cwd / "utf8").write_bytes("é世".encode())
    (d.cwd / "raw").write_bytes(bytes([255, 0, 128]))
    checks = [
        {"name": "UTF-8 exceeds 4", "check": "file_size_greater_than", "params": {"path": "utf8", "bytes": 4}},
        {"name": "binary under 4", "check": "file_size_less_than", "params": {"path": "raw", "bytes": 4}},
        {"name": "binary equals threshold", "check": "file_size_less_than", "params": {"path": "raw", "bytes": 3}},
    ]
    run, data = d.run(checks, "--output-dir", "out")
    assert run.returncode == 1
    assert [r["outcome"] for r in data["test_results"]] == ["passed", "passed", "failed"]
    assert [r["details"]["size"] for r in data["test_results"]] == [5, 3, 3]

def invalid_file_threshold(d):
    checks = [{"name": str(i), "check": "file_size_greater_than",
               "params": {"path": "present", "bytes": value}}
              for i, value in enumerate(("typo", -1, 1.5, None))]
    run, data = d.run(checks, "--output-dir", "out")
    assert run.returncode == 2 and data["outcomes"]["invalid_input"] == len(checks)
    del checks[0]["params"]["bytes"]
    run, data = d.run(checks[:1], "--output-dir", "out")
    assert run.returncode == 0 and data["test_results"][0]["details"]["threshold"] == 0

def binary_file_comparison(d):
    for path, payload in (("first", b"\xff\x00"), ("second", b"\xff\x00"), ("third", b"\xfe\x00")):
        (d.cwd / path).write_bytes(payload)
    checks = [{"name": path, "check": "two_files_equal", "params": {"path_a": "first", "path_b": path}}
              for path in ("second", "third")]
    run, data = d.run(checks, "--output-dir", "out")
    assert run.returncode == 1
    assert [r["outcome"] for r in data["test_results"]] == ["passed", "failed"]
    assert all(r["details"]["size_a"] == r["details"]["size_b"] == 2 for r in data["test_results"])
    (d.cwd / "second").unlink()
    run, data = d.run(checks[:1], "--output-dir", "out")
    assert run.returncode == 2 and data["outcomes"]["evaluator_error"] == 1

def bounded_file_diagnostics(d):
    content = "é" * 6500
    (d.cwd / "large").write_text(content)
    check = {"name": "large detail", "check": "file_contains", "params": {"path": "large", "expected": content}}
    observations = []
    for options, settings in [((), {}), (("--parallel-workers", "4"), {}), ((), {"setup": "true"})]:
        run, data = d.run([check], "--output-dir", "out", *options, **settings)
        assert run.returncode == 0
        row = data["test_results"][0]
        assert row["details"]["diagnostics_truncated"] and "expected" not in row["details"]
        assert row["details"] == row["attempts"][0]["details"]
        observations.append(row["details"])
    assert observations[0] == observations[1] == observations[2]

def existence_batch_parity(d):
    checks = [
        {"name": "parity present", "id": "keep-id", "check": " file_exists ",
         "params": {"path": " ./present "}, "description": " keep description ",
         "retry": "0", "timeout_seconds": "7", "tags": ["one"], "groups": ["default"]},
        {"name": "parity missing", "check": "file_exists", "params": {"path": "absent"}},
        {"name": "parity expected absence", "check": "file_does_not_exist", "params": {"path": "absent"}},
        {"name": "parity unexpected presence", "check": "file_does_not_exist", "params": {"path": "present"}},
        {"name": "parity unread path", "check": "file_exists", "params": {"path": " .. "}},
        {"name": "parity absent path", "check": "file_exists", "params": {"path": True}},
        {"name": "parity skipped", "check": "file_exists", "params": {"path": "present"},
         "skip": True, "skip_reason": " deferred "},
        {"name": "parity tolerated types", "check": "file_exists", "params": {"path": "present"},
         "skip": "true", "tags": {}, "description": 7, "depends_on": False},
    ]
    observed = []
    for options in ((), ("--parallel-workers", "4"), ("--filter", "parity")):
        run, data = d.run(checks, "--output-dir", "out", *options)
        assert run.returncode == 2
        for case in data["test_results"]:
            for attempt in case["attempts"]:
                attempt.pop("duration_ms")
        observed.append({key: data[key] for key in ("gate", "coverage", "outcomes", "test_results")})
    assert observed[0] == observed[1] == observed[2]
    rows = observed[0]["test_results"]
    assert [case["outcome"] for case in rows] == [
        "passed", "failed", "passed", "failed", "invalid_input", "invalid_input", "skipped", "passed"]
    assert rows[0]["id"] == "keep-id" and rows[0]["description"] == "keep description"
    assert rows[6]["message"] == "deferred"

def mixed_scheduler_order(d):
    low = file_case("low")
    medium = {"name": "medium", "check": "file_contains",
              "params": {"path": "present", "expected": "content"}}
    (d.cwd / "present").write_text("content")
    high = {"name": "high", "check": "http_status", "skip": True}
    plans = [
        ([low, medium, high], ["high", "medium", "low"]),
        ([{**low, "retry": 1}, medium, high], ["low", "medium", "high"]),
        ([low, medium, {**high, "depends_on": ["low"]}], ["low", "medium", "high"]),
        ([high, medium, low], ["high", "medium", "low"]),
    ]
    for checks, expected in plans:
        run, data = d.run(checks, "--output-dir", "out", "--parallel-workers", "4")
        assert run.returncode == 0, run.stdout
        assert [row["name"] for row in data["test_results"]] == expected
        assert {row["name"]: row["outcome"] for row in data["test_results"]} == {
            "low": "passed", "medium": "passed", "high": "skipped"}

def cli_rejects_ambiguous_flags(d):
    d.path.write_text(json.dumps({"name": "options", "setup": "touch marker",
                                  "tests": [file_case("control")]}))
    for bad in [("--identitty", "unknown.json"), ("--filter",), ("--filter=",),
                ("--policy-stage", "relase"), ("--parallel-workers", "many"),
                ("unexpected.json",)]:
        run = d.cli("run", str(d.path), "--output-dir", "out", "--json", *bad)
        assert run.returncode == 2 and json.loads(run.stdout)["ok"] is False, bad
        assert not (d.cwd / "marker").exists() and not d.output.exists(), bad
    run = d.cli("run", "--config=" + str(d.path), "--output-dir=out", "--filter=control", "--json")
    assert run.returncode == 0 and (d.cwd / "marker").exists()


def invalid_policy_environment(d):
    d.path.write_text(json.dumps({"name": "environment policy", "setup": "touch marker",
                                 "tests": [file_case("control")]}))
    cmd = [d.runtime, "run", str(d.source / "main.kujo"), "run", str(d.path), "--json"]
    environment = {**os.environ, "KUJO_EVAL_POLICY_STAGE": "relase"}
    result = subprocess.run(cmd, cwd=d.cwd, capture_output=True, text=True, timeout=15, env=environment)
    assert result.returncode == 2 and "policy stage" in json.loads(result.stdout)["error"]
    assert not (d.cwd / "marker").exists()
    result = subprocess.run(cmd + ["--policy-stage", "local"], cwd=d.cwd,
                            capture_output=True, text=True, timeout=15, env=environment)
    assert result.returncode == 0 and (d.cwd / "marker").exists()


def explicit_import_errors(d):
    target = d.cwd / "eval.json"
    for payload in (None, '{}', '[]', '[{}]', '['):
        if payload is not None:
            d.path.write_text(payload)
        rejected = d.cli("init", "--from", str(d.path))
        assert rejected.returncode == 1 and json.loads(rejected.stdout)["ok"] is False
        assert not target.exists()
    d.path.write_text(json.dumps([file_case("imported")]))
    assert d.cli("init", "--from-scout", str(d.path)).returncode == 0
    original = target.read_bytes()
    d.path.write_text('[]')
    assert d.cli("init", "--from", str(d.path)).returncode == 1
    assert target.read_bytes() == original


def watch_empty_and_missing(d):
    for positional, remove in ((False, False), (True, True)):
        d.path.write_text(json.dumps({"name": "initial", "tests": [file_case("control")]}))
        selector = [str(d.path)] if positional else ["--config", str(d.path)]
        cmd = [d.runtime, "run", str(d.source / "main.kujo"), "watch", *selector,
               "--output-dir", "out", "--poll-ms", "50", "--max-loops", "14"]
        with subprocess.Popen(cmd, cwd=d.cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:
            try:
                assert process.stdout.readline().startswith(f"Watching {d.path} ")
                if remove:
                    d.path.unlink()
                else:
                    pending = d.cwd / "replacement.json"
                    pending.write_text("")
                    pending.replace(d.path)
                out, err = process.communicate(timeout=15)
                expected = "Cannot read watched config" if remove else '"ok":false'
                assert process.returncode == 2 and expected in out, (out, err)
                assert not d.output.exists()
            finally:
                if process.poll() is None:
                    process.kill()


def compare_rejects_inconsistent_observations(d):
    run, _ = d.run([file_case("first"), file_case("second", skip=True)], "--output-dir", "out")
    assert run.returncode == 0
    source = "out/last_run.json"
    for field, value in (("counts", None), ("passed", False), ("skipped", True),
                         ("definition_sha256", ""), ("definition_sha256", "g" * 64),
                         ("definition_sha256", "é" * 32), ("definition_sha256", "a" * 63 + "\n"),
                         ("id", ""), ("trial", 2)):
        saved = json.loads(d.read("last_run.json"))
        if field == "counts":
            saved["data"].update(passed=2, skipped=0)
        else:
            saved["data"]["test_results"][0][field] = value
        (d.cwd / "broken.json").write_text(json.dumps(saved))
        assert d.cli("compare", source, "broken.json").returncode == 2, field
        assert d.cli("baseline", "broken.json", "baseline.json").returncode == 2, field
        assert not (d.cwd / "baseline.json").exists()
    comparison = d.cli("compare", source, source)
    assert comparison.returncode == 0 and json.loads(comparison.stdout)["data"]["eligibility"] == "compatible"


def comparable_trial_provenance(d):
    options = identity(d)
    path = d.cwd / "identity.json"
    meta = json.loads(path.read_text())
    checks = [file_case("control")]
    meta["execution_mode"] = "live"
    path.write_text(json.dumps(meta))
    assert d.run(checks, "--output-dir", "live", "--repeat", "2", *options)[0].returncode == 0
    meta["execution_mode"] = "replay"
    path.write_text(json.dumps(meta))
    assert d.run(checks, "--output-dir", "replay", "--repeat", "2", *options)[0].returncode == 0
    comparison = json.loads(d.cli("compare", "live/last_run.json", "replay/last_run.json").stdout)["data"]
    assert comparison["eligibility"] == "partially_comparable" and "execution_mode" in comparison["differences"]

    interrupted = json.loads((d.cwd / "live/last_run.json").read_text())
    data = interrupted["data"]
    data["cancelled"] = True
    data["trial_summary"].update(recorded=1, passed=1, not_executed=1)
    data["trials"] = data["trials"][:1]
    data["test_results"] = data["test_results"][:1]
    data.update(total=1, passed=1)
    (d.cwd / "interrupted.json").write_text(json.dumps(interrupted))
    comparison = json.loads(d.cli("compare", "live/last_run.json", "interrupted.json").stdout)["data"]
    assert comparison["eligibility"] == "partially_comparable" and "trial_completion" in comparison["differences"]

def comparison_respects_execution_workers(d):
    checks = [file_case("control")]
    for output, workers in (("serial", "1"), ("parallel", "4")):
        run, _ = d.run(checks, "--output-dir", output, "--parallel-workers", workers)
        assert run.returncode == 0
    comparison = d.cli("compare", "serial/last_run.json", "parallel/last_run.json")
    result = json.loads(comparison.stdout)["data"]
    assert comparison.returncode == 0 and result["eligibility"] == "partially_comparable"
    assert "parallel_workers" in result["differences"]

def comparison_explains_additional_context_changes(d):
    assert d.run([file_case("control")], "--output-dir", "out")[0].returncode == 0
    snapshot = json.loads(d.read("last_run.json"))
    snapshot["data"].setdefault("comparison_context", {})["executor_image_sha256"] = "a" * 64
    (d.cwd / "other-context.json").write_text(json.dumps(snapshot))
    comparison = d.cli("compare", "out/last_run.json", "other-context.json")
    result = json.loads(comparison.stdout)["data"]
    assert comparison.returncode == 0 and result["eligibility"] == "partially_comparable"
    assert "comparison_context" in result["differences"]


def comparison_preserves_inconclusive_gate(d):
    checks = [file_case("control")]
    teardown = "test ! -e outage"
    assert d.run(checks, "--output-dir", "before", teardown=teardown)[0].returncode == 0
    (d.cwd / "present").unlink()
    (d.cwd / "outage").touch()
    assert d.run(checks, "--output-dir", "after", teardown=teardown)[0].returncode == 2

    for left, right, verdicts in (
            ("before", "after", ["pass", "inconclusive"]),
            ("after", "before", ["inconclusive", "pass"])):
        process = d.cli("compare", f"{left}/last_run.json", f"{right}/last_run.json")
        result = json.loads(process.stdout)["data"]
        assert process.returncode == 0 and result["eligibility"] == "partially_comparable", result
        assert "inconclusive_gate" in result["differences"]
        assert not result["regression"] and not result["improvement"]
        assert [result[f"run_{side}"]["verdict"] for side in ("a", "b")] == verdicts
        assert result["cases"][0]["change"] == "outcome_changed"

    (d.cwd / "present").touch()
    assert d.run(checks, "--output-dir", "same-cases", teardown=teardown)[0].returncode == 2
    result = json.loads(d.cli("compare", "before/last_run.json", "same-cases/last_run.json",
                              "--summary-only").stdout)["data"]
    assert result["run_a"]["verdict"] == "pass" and result["run_b"]["verdict"] == "inconclusive"
    assert result["case_change_counts"]["unchanged"] == 1


def comparison_does_not_infer_unrecorded_gates(d):
    checks = [file_case("control")]
    assert d.run(checks, "--output-dir", "before")[0].returncode == 0
    (d.cwd / "present").unlink()
    assert d.run(checks, "--output-dir", "after")[0].returncode == 1
    before = "before/last_run.json"
    published = d.cwd / "after/last_run.json"
    snapshot = json.loads(published.read_bytes())
    del snapshot["data"]["gate"]
    (d.cwd / "missing-gate.json").write_text(json.dumps(snapshot))
    result = json.loads(d.cli("compare", before, "missing-gate.json").stdout)["data"]
    assert result["eligibility"] == "partially_comparable", result
    assert result["run_b"]["verdict"] is None and not result["regression"]
    assert "unrecorded_gate" in result["differences"]
    assert result["cases"][0]["after"] == "failed"


def comparison_explains_all_context_changes(d):
    assert d.run([file_case("control")], "--output-dir", "out")[0].returncode == 0
    snapshot = json.loads(d.read("last_run.json"))
    for path, context in (("left.json", {"executor_image_sha256": "a" * 64}),
                          ("right.json", {"environment_sha256": "b" * 64, "executor_image_sha256": "c" * 64})):
        snapshot["data"]["comparison_context"] = context
        (d.cwd / path).write_text(json.dumps(snapshot))
    process = d.cli("compare", "left.json", "right.json")
    assert process.returncode == 0
    assert set(json.loads(process.stdout)["data"]["differences"]) == {
        "environment_sha256", "comparison_context"}


def comparison_summary_keeps_case_counts(d):
    old = [file_case("first"), file_case("removed", False), file_case("updated"), file_case("same")]
    assert d.run(old, "--output-dir", "before")[0].returncode == 1
    (d.cwd / "present").unlink()
    new = [file_case("first"), file_case("added", False),
           file_case("updated", False), file_case("same")]
    assert d.run(new, "--output-dir", "after")[0].returncode == 1
    args = ("compare", "before/last_run.json", "after/last_run.json")
    full = d.cli(*args)
    brief = d.cli(*args, "--summary-only")
    assert full.returncode == brief.returncode == 0
    result = json.loads(full.stdout)["data"]
    compact = json.loads(brief.stdout)["data"]
    expected = {"added": 1, "removed": 1, "changed_definition": 1,
                "outcome_changed": 2, "unchanged": 0}
    assert result.get("case_change_counts") == expected and "cases" not in compact
    rows = result.pop("cases")
    assert {change: sum(row["change"] == change for row in rows) for change in expected} == expected
    assert result == compact

    (d.cwd / "legacy.json").write_text('{"passed":1,"failed":0,"total":1}')
    legacy = d.cli("compare", "legacy.json", "legacy.json", "--summary-only")
    assert legacy.returncode == 0
    data = json.loads(legacy.stdout)["data"]
    assert data["eligibility"] == "legacy_unverified"
    assert data["run_a"]["verdict"] is None and data["run_b"]["verdict"] is None
    assert all(count == 0 for count in data["case_change_counts"].values())
    assert d.cli("compare", "missing.json", "legacy.json", "--summary-only").returncode == 2

def comparison_respects_unverified_bound_evidence(d):
    (d.cwd / "subject").write_text("candidate")
    options = identity(d, subject_path="subject")
    checks = [file_case("control")]
    setup = "if test -f disturb; then rm present; printf changed > subject; fi"
    run, before = d.run(checks, "--output-dir", "before", *options, setup=setup)
    assert run.returncode == 0 and before["evidence_verified"]
    (d.cwd / "disturb").touch()
    run, after = d.run(checks, "--output-dir", "after", *options, setup=setup)
    assert run.returncode == 2 and after["failed"] == 1 and not after["evidence_verified"]
    result = json.loads(d.cli("compare", "before/last_run.json", "after/last_run.json").stdout)["data"]
    assert result["eligibility"] == "partially_comparable" and "bound_evidence" in result["differences"]
    assert not result["regression"] and result["cases"][0]["after"] == "failed"

def comparison_reconciles_matching_suite_definitions(d):
    checks = [file_case("first"), file_case("second")]
    assert d.run(checks, "--output-dir", "before")[0].returncode == 0
    (d.cwd / "present").unlink()
    assert d.run(checks, "--output-dir", "after")[0].returncode == 1
    chosen = d.cwd / "after/last_run.json"
    retained = json.loads(chosen.read_text())
    for mismatch in ("population", "definition"):
        snapshot = json.loads(json.dumps(retained))
        data = snapshot["data"]
        if mismatch == "population":
            data["test_results"].pop()
            data.update(total=1, failed=1)
        else:
            data["test_results"][1]["definition_sha256"] = "a" * 64
        (d.cwd / "mismatch.json").write_text(json.dumps(snapshot))
        result = json.loads(d.cli("compare", "before/last_run.json", "mismatch.json").stdout)["data"]
        assert result["eligibility"] == "partially_comparable" and "case_" + mismatch in result["differences"]
        assert not result["regression"] and not result["improvement"]
        assert any(row["change"] == "outcome_changed" for row in result["cases"])
    control = json.loads(d.cli("compare", "before/last_run.json", "after/last_run.json").stdout)["data"]
    assert control["eligibility"] == "compatible" and control["regression"]

def keep_unreadable_history(d):
    run, _ = d.run([file_case("old")], "--output-dir", "out", "--artifact-checksums")
    assert run.returncode == 0
    old_run = (d.output / "last_run.json").read_bytes()
    history = d.output / "history.json"
    original_history = history.read_bytes()
    corrupt = b'{"unexpected":true}'
    history.write_bytes(corrupt)
    result, _ = d.run([file_case("new")], "--output-dir", "out", setup="touch marker")
    assert result.returncode == 2 and "history.json" in json.loads(result.stdout)["error"]
    assert history.read_bytes() == corrupt and (d.output / "last_run.json").read_bytes() == old_run
    assert not (d.cwd / "marker").exists()
    report = d.cli("report", "--history", "--output-dir", "out")
    assert report.returncode == 2 and "history.json" in report.stdout
    history.write_bytes(original_history)
    result, _ = d.run([file_case("new")], "--output-dir", "out", setup="touch marker")
    assert result.returncode == 0 and (d.cwd / "marker").exists()
    assert len(json.loads(history.read_text())) == 2


def cached_report_selection(d):
    run, _ = d.run([file_case("old")], "--output-dir", "out")
    assert run.returncode == 0
    old = (d.output / "last_run.json").read_bytes()
    args = ("report", str(d.path), "--output-dir", "out", "--json")
    assert d.cli(*args).returncode == 0
    for flag in (("--policy-stage", "release"), ("--filter", "absent"), ("--only-failed",)):
        rejected = d.cli(*args, *flag)
        assert rejected.returncode == 2 and "--rerun" in json.loads(rejected.stdout)["error"], flag
    d.path.write_text(json.dumps({"name": "different", "setup": "touch marker",
                                 "tests": [file_case("new")]}))
    rejected = d.cli(*args)
    assert rejected.returncode == 2 and "--rerun" in json.loads(rejected.stdout)["error"]
    plan = d.cli(*args, "--dry-run")
    assert plan.returncode == 0 and json.loads(plan.stdout)["data"]["test_names"] == ["new"]
    assert not (d.cwd / "marker").exists() and (d.output / "last_run.json").read_bytes() == old
    archived = d.cli("report", "--output-dir", "out", "--json")
    assert archived.returncode == 0 and json.loads(archived.stdout)["data"]["from_cache"]
    assert d.cli(*args, "--rerun").returncode == 0 and (d.cwd / "marker").exists()


def byte_diff_and_completion(d):
    left, right = d.cwd / "left", d.cwd / "right"
    left.write_bytes(b"\xff\x00")
    right.write_bytes(left.read_bytes())
    assert d.cli("diff", "left", "right").returncode == 0
    right.write_text("é🌍")
    result = d.cli("diff", "left", "right")
    assert result.returncode == 1 and "2 bytes" in result.stdout and "6 bytes" in result.stdout
    assert d.cli("diff", "left", "absent").returncode == 1
    bad = d.cli("completion", "--shell", "oops")
    assert bad.returncode == 2 and "shell" in json.loads(bad.stdout)["error"]
    for name in ("bash", "zsh", "fish"):
        completion = d.cli("completion", "--shell", name)
        assert completion.returncode == 0 and "verify-manifest completion" in completion.stdout


def export_command_selection(d):
    observed = file_case("file")
    observed["params"]["command"] = "not-an-executed-file-command"
    checks = [command_case("command\ncase description", "test -e present"),
              command_case("excluded", "touch excluded", skip=True), observed]
    d.path.write_text(json.dumps({"name": "suite\r\nsecond line", "tests": checks}))
    result = d.cli("export", str(d.path))
    assert result.returncode == 0
    lines = (d.cwd / "exported_suite.sh").read_text().splitlines()
    assert [line for line in lines if line and not line.startswith("#")] == ["test -e present"]
    assert "# Generated by Eval — export of suite second line" in lines
    assert "# Test: command case description (command_succeeds)" in lines



def export_preserves_source(d):
    config = json.dumps({"name": "export source", "tests": [command_case("command", "true")]}).encode()
    d.path.write_bytes(config)
    (d.cwd / "nested").mkdir()
    source_alias = d.cwd / "input-alias.json"
    source_alias.symlink_to(d.path.name)
    for source_path, destination in (("suite.json", "nested/../suite.json"),
                                     ("input-alias.json", "suite.json"),
                                     ("suite.json", "input-alias.json")):
        result = d.cli("export", source_path, "--output", destination)
        assert result.returncode == 1 and "source suite" in result.stdout
        assert d.path.read_bytes() == config and source_alias.is_symlink()
    default_path = d.cwd / "exported_suite.sh"
    default_path.write_bytes(config)
    result = d.cli("export", str(default_path))
    assert result.returncode == 1 and default_path.read_bytes() == config
    result = d.cli("export", str(d.path))
    assert result.returncode == 0 and "true" in default_path.read_text()


def preserve_unowned_backups(d):
    d.output.mkdir()
    unrelated = d.output / "operator-notes.txt.bak"
    unrelated.write_bytes(b"handwritten evidence")
    derived = d.output / "eval-report.md.bak"
    derived.write_bytes(b"old generated report")
    result, _ = d.run([file_case("ok")], "--output-dir", "out", aux_artifact_retention_files=0)
    assert result.returncode == 0
    assert unrelated.exists() and unrelated.read_bytes() == b"handwritten evidence"
    assert not derived.exists()


def reject_invalid_context_options(d):
    d.path.write_text(json.dumps({"name": "context control", "setup": "touch marker",
                                 "tests": [file_case("ok")]}))
    for flag, value in (("--identity", []), ("--identity", None),
                        ("--subject-context", {"run_id": 5}),
                        ("--subject-context", {"input_evidence_ids": ["ref", " ref "]})):
        context = d.cwd / "context.json"
        context.write_text(json.dumps(value))
        result = d.cli("run", str(d.path), "--json", "--output-dir", "out", flag, str(context))
        assert result.returncode == 2 and json.loads(result.stdout)["ok"] is False, (flag, value)
        assert not (d.cwd / "marker").exists() and not d.output.exists()
    context.write_text(json.dumps({"run_id": "workflow-42", "input_evidence_ids": ["ref-1", "ref-2"]}))
    result = d.cli("run", str(d.path), "--json", "--output-dir", "out", "--subject-context", str(context))
    assert result.returncode == 0 and (d.cwd / "marker").exists()
    projected = json.loads(d.read("evaluation-result.json"))
    assert projected["subject"]["run_id"] == "workflow-42" and projected["input_evidence_ids"] == ["ref-1", "ref-2"]


def receipt_identity_structure(d):
    run, _ = d.run([file_case("ok")], "--output-dir", "out", *identity(d), acceptance={"mode": "strict"})
    assert run.returncode == 0
    saved = json.loads(d.read("last_run.json"))
    receipt = json.loads(d.read("eval-receipt.json"))
    changed = saved["data"]["identity"]
    changed["context"]["oracle_sha256"] = "not-a-digest"
    receipt["identity"] = changed
    rewrite_bound_result(d, saved, receipt)
    verify = d.cli("verify-receipt", "out/eval-receipt.json", "--json")
    assert verify.returncode == 2 and json.loads(verify.stdout)["ok"] is False


def manifest_binds_receipt(d):
    result, _ = d.run([file_case("ok")], "--output-dir", "out", "--artifact-checksums")
    assert result.returncode == 0
    manifest_path = d.output / "artifact-manifest.json"
    path = d.output / "eval-receipt.json"
    manifest = json.loads(manifest_path.read_bytes())
    assert any(row.get("path") == "out/eval-receipt.json" for row in manifest["artifacts"])
    original = path.read_bytes()
    path.write_bytes(original + b" ")
    assert d.cli("verify-manifest", "--output-dir", "out", "--json").returncode == 1
    original_manifest = manifest_path.read_bytes()
    assert d.cli("report", "--output-dir", "out", "--json").returncode == 1
    assert manifest_path.read_bytes() == original_manifest
    path.write_bytes(original)
    # A legacy manifest may predate the receipt entry and can be upgraded without a rerun.
    for rows in (manifest["artifacts"], manifest["checksums"]["entries"]):
        rows[:] = [row for row in rows if row["path"] != "out/eval-receipt.json"]
    manifest_path.write_text(json.dumps(manifest))
    assert d.cli("report", "--output-dir", "out", "--json").returncode == 0
    promoted = json.loads(manifest_path.read_bytes())
    assert any(row["path"] == "out/eval-receipt.json" and row["sha256"] == digest(original)
               for row in promoted["checksums"]["entries"])


def cached_projection_integrity(d):
    def projection():
        return json.loads(d.read("evaluation-result.json"))
    def verify_links(record):
        assert {r["$ref"] for r in record["evidence"]} == {r["id"] for r in record["evidence_refs"]}
        for ref in record["evidence_refs"]:
            assert ref["integrity"]["sha256"] == digest((d.cwd / ref["uri"].removeprefix("file:")).read_bytes())
    assert d.run([file_case("ok")], "--output-dir", "out", "--artifact-checksums")[0].returncode == 0
    initial = projection()
    verify_links(initial)
    receipt = (d.output / "eval-receipt.json").read_bytes()
    assert d.cli("report", "--output-dir", "out", "--format", "junit").returncode == 0
    rendered = projection()
    verify_links(rendered)
    for key in ("result_id", "subject", "verdict", "started_at", "finished_at", "evaluator"):
        assert rendered[key] == initial[key], key
    assert any(r["uri"].endswith("eval-report.xml") for r in rendered["evidence_refs"])
    assert (d.output / "eval-receipt.json").read_bytes() == receipt
    assert d.cli("verify-manifest", "--output-dir", "out").returncode == 0
    assert d.run([file_case("next")], "--output-dir", "out")[0].returncode == 0
    assert not ({r["id"] for r in initial["evidence_refs"]} & {r["id"] for r in projection()["evidence_refs"]})


def reject_inconsistent_cached_projection(d):
    assert d.run([file_case("ok")], "--output-dir", "out")[0].returncode == 0
    path = d.output / "evaluation-result.json"
    original = path.read_bytes()
    manifest = (d.output / "artifact-manifest.json").read_bytes()
    for changes in ({"verdict": "fail"}, {"checks": {"passed": 42}}, {"evaluation_status": "error"}):
        projection = {**json.loads(original), **changes}
        path.write_text(json.dumps(projection))
        refused = d.cli("report", "--output-dir", "out", "--json")
        assert refused.returncode == 1 and json.loads(refused.stdout)["ok"] is False
        assert (d.output / "artifact-manifest.json").read_bytes() == manifest
    path.write_bytes(original)
    assert d.cli("report", "--output-dir", "out", "--json").returncode == 0


def numeric_tolerance_parity(d):
    (d.cwd / "measure.json").write_text('{"value":104}')
    local = {"name": "file", "check": "json_value_equals",
             "params": {"path": "measure.json", "json_path": "value", "expected": 100, "tolerance": 4}}
    command = {"name": "command", "check": "command_stdout_json_path_equals",
               "params": {"command": "cat measure.json", "json_path": "value", "expected": 100, "tolerance": 4}}
    run, data = d.run([local, command], "--output-dir", "out")
    assert run.returncode == 0 and data["passed"] == 2
    for check in (local, command):
        check["params"]["tolerance"] = 3
    run, data = d.run([local, command], "--output-dir", "out")
    assert run.returncode == 1 and data["failed"] == 2
    for check in (local, command):
        check["params"]["tolerance"] = -1
        if "command" in check["params"]:
            check["params"]["command"] = "touch marker"
        run, data = d.run([check], "--output-dir", "out")
        assert run.returncode == 2 and data["outcomes"]["invalid_input"] == 1
        assert not (d.cwd / "marker").exists()
    (d.cwd / "measure.json").write_text('{"value":-9223372036854775808}')
    local["params"].update(expected=9223372036854775807, tolerance=1)
    run, data = d.run([local], "--output-dir", "out")
    assert run.returncode == 1 and data["failed"] == 1


def reject_non_baseline_replacement(d):
    assert d.run([file_case("ok")], "--output-dir", "out")[0].returncode == 0
    target = d.cwd / "other.json"
    original = b'{"operator_notes":"carry forward"}'
    target.write_bytes(original)
    previous = digest(original)
    result = d.cli("baseline", "out/last_run.json", "other.json", "--previous-sha256", previous)
    assert result.returncode == 2 and json.loads(result.stdout)["ok"] is False
    assert target.read_bytes() == original and not (d.cwd / f"other.json.{previous}").exists()


def manifest_rejects_path_aliases(d):
    assert d.run([file_case("ok")], "--output-dir", "out", "--artifact-checksums")[0].returncode == 0
    manifest = json.loads(d.read("artifact-manifest.json"))
    artifact = manifest["artifacts"][0]
    checksum = next(row for row in manifest["checksums"]["entries"] if row["path"] == artifact["path"])
    alias = "./" + artifact["path"]
    manifest["artifacts"].append({**artifact, "path": alias})
    manifest["checksums"]["entries"].append({**checksum, "path": alias})
    (d.output / "altered.json").write_text(json.dumps(manifest))
    result = d.cli("verify-manifest", "--manifest", "out/altered.json", "--json")
    assert result.returncode == 1 and json.loads(result.stdout)["ok"] is False


def summary_channel_preserves_control_inputs(d):
    d.path.write_text(json.dumps({"name": "protected inputs", "setup": "touch marker",
                                 "tests": [file_case("ok")]}))
    base = ("run", str(d.path), "--json", "--output-dir", "out")
    identity_options = identity(d)
    subject = d.cwd / "context.json"
    subject.write_text('{"run_id":"workflow-42"}')
    for selected, options in (("suite.json", ()), ("identity.json", identity_options),
                              ("context.json", ("--subject-context", "context.json"))):
        path = d.cwd / selected
        original = path.read_bytes()
        run = d.cli(*base, *options, "--summary-channel-path", selected)
        assert run.returncode == 2 and json.loads(run.stdout)["ok"] is False
        assert path.read_bytes() == original and not (d.cwd / "marker").exists()


def partial_stage_inherits_settings(d):
    checks = [command_case("allowed command", "echo ok")]
    checks[0]["params"].pop("allowed_commands", None)
    options = {"require_command_policy": True, "path_policy_mode": "allowlist-required",
               "allowed_commands": ["echo"], "allowed_paths": ["./present"],
               "policy_stage_overlays": {"ci": {"redaction_audit_mode": True}}}
    result, _ = d.run(checks, "--policy-stage", "ci", "--output-dir", "out", **options)
    assert result.returncode == 0, result.stdout[:450]
    inspection = d.cli("policy-explain", str(d.path), "--policy-stage", "ci", "--json")
    assert inspection.returncode == 0
    view = json.loads(inspection.stdout)["data"]
    policy = view["effective_policy"]
    assert policy["allowed_commands"] == ["echo"] and policy["allowed_paths"] == ["./present"]
    assert view["strict_command_policy_enforced"] and view["path_allowlist_enforced"]
    assert view["stage_overlay"] == {"redaction_audit_mode": True}
    options["policy_stage_overlays"]["ci"]["allowed_commands"] = []
    result, _ = d.run(checks, "--policy-stage", "ci", "--output-dir", "out", **options)
    assert result.returncode == 2
    profiled, _ = d.run(checks, "--policy-stage", "ci", "--output-dir", "out", policy_profile="strict-ci",
                        policy_stage_overlays={"ci": {"redaction_audit_mode": True}})
    assert profiled.returncode == 0, profiled.stdout[:450]


def malformed_policy_overlays(d):
    for overlay in ({"relase": {}}, {"": {}}, {"ci": True}, {"ci": {"require_command_policy": "true"}},
                    {"ci": {"allowed_commands": ["echo", 1]}},
                    {"ci": {"path_policy_mode": "allowlist-requred"}}):
        result, _ = d.run([file_case("control")], "--policy-stage", "ci", "--output-dir", "out",
                          setup="touch marker", policy_stage_overlays=overlay)
        assert result.returncode == 2 and "policy_stage_overlays" in json.loads(result.stdout)["error"], overlay
        assert not (d.cwd / "marker").exists()
        lint = d.cli("lint", str(d.path), "--json")
        assert lint.returncode == 1 and "policy_stage_overlays" in lint.stdout


def invalid_execution_budgets(d):
    for key, value, suite_field in (("timeout_seconds", "1s", True), ("timeout_seconds", -1, False),
                                    ("timeout_seconds", 10**16, False), ("retry", "twice", False)):
        check = command_case("control", "touch observed")
        settings = {"setup": "touch marker"}
        if suite_field:
            settings[key] = value
        else:
            check[key] = value
        run, _ = d.run([check], "--output-dir", "out", **settings)
        assert run.returncode == 2 and key in json.loads(run.stdout)["error"], (key, value)
        assert not (d.cwd / "marker").exists() and not (d.cwd / "observed").exists()
    run, data = d.run([command_case("valid", "touch observed", retry="1", timeout_seconds="2")],
                      "--output-dir", "out", timeout_seconds="3")
    assert run.returncode == 0 and data["passed"] == 1


def dry_plan_blocks_unavailable_dependencies(d):
    checks = [file_case("leaf", depends_on=["middle"]), file_case("middle", depends_on=["root"]),
              file_case("root", skip=True), file_case("other")]
    plan, data = d.run(checks, "--dry-run", setup="touch marker")
    assert plan.returncode == 0 and data["test_names"] == ["other"] and data["test_count"] == 1
    assert data["blocked_test_names"] == ["middle", "leaf"] and data["planned_cases"] == 4
    assert not (d.cwd / "marker").exists()
    run, actual = d.run(checks, "--output-dir", "out")
    assert run.returncode == 0
    assert [row["name"] for row in actual["test_results"] if row["outcome"] == "blocked"] == data["blocked_test_names"]


def cleanup_controls_dependencies_and_stop(d):
    checks = [file_case("upstream"), command_case("dependent", "touch marker", depends_on=["upstream"]),
              file_case("later")]
    result, data = d.run(checks, "--output-dir", "out", after_each="false")
    assert result.returncode == 2
    assert [row["outcome"] for row in data["test_results"]] == ["passed", "blocked", "passed"]
    assert not (d.cwd / "marker").exists()
    stopped, data = d.run(checks, "--output-dir", "out", after_each="false", stop_on_failure=True)
    assert stopped.returncode == 2
    assert [row["outcome"] for row in data["test_results"]] == ["passed", "not_executed", "not_executed"]
    assert data["lifecycle"][0]["outcome"] == "evaluator_error"
    assert d.cli("verify-receipt", "out/eval-receipt.json", "--json").returncode == 0


def teardown_cancellation_ends_cohort(d):
    result, data = d.run([file_case("control")], "--output-dir", "out", "--repeat", "3",
                         teardown="kill -TERM $$")
    assert result.returncode == 2
    assert data["cancelled"] is True and data["trial_summary"]["recorded"] == 1
    assert data["trial_summary"]["not_executed"] == 2 and data["lifecycle"][-1]["outcome"] == "cancelled"
    assert d.cli("verify-receipt", "out/eval-receipt.json", "--json").returncode == 0


def json_shape_rejects_invalid_key_spec(d):
    for required in ("name", [4], [""]):
        local = {"name": "file", "check": "json_matches_shape",
                 "params": {"json": '{"name":1}', "required_keys": required}}
        cmd = {"name": "cmd", "check": "stdout_json_matches_shape",
               "params": {"command": "touch marker && echo '{}'", "required_keys": required}}
        run, data = d.run([local, cmd], "--output-dir", "out")
        assert run.returncode == 2 and data["outcomes"]["invalid_input"] == 2
        assert not (d.cwd / "marker").exists()
    good = {"name": "shape", "check": "json_matches_shape",
            "params": {"json": '{"key":1,"extra":2}', "shape": " key "}}
    run, data = d.run([good], "--output-dir", "out")
    assert run.returncode == 0 and data["test_results"][0]["details"]["extra_keys"] == ["extra"]


def environment_values_are_exact(d):
    variable = "KUJO_EVAL_QUALIFY_EXACT_ENV"
    check = {"name": "environment", "check": "env_var_equals", "params": {"name": variable, "expected": ""}}
    cmd = [d.runtime, "run", str(d.source / "main.kujo"), "run", str(d.path), "--json", "--output-dir", "out"]
    env = {k: v for k, v in os.environ.items() if k != variable}
    for expected, observed, status in (("", None, 1), ("", "", 0), (" hi ", " hi ", 0),
                                       (" hi ", "hi", 1), (None, "", 2)):
        check["params"]["expected"] = expected
        d.path.write_text(json.dumps({"name": "environment", "tests": [check]}))
        process = subprocess.run(cmd, cwd=d.cwd, env=env if observed is None else {**env, variable: observed},
                                 capture_output=True, text=True, timeout=15)
        assert process.returncode == status, (expected, observed, process.stdout[:500])

def environment_assertions_keep_values_private(d):
    variable = "KUJO_EVAL_QUALIFY_PRIVATE_VALUE"
    expected = "fixture-value-expected"
    actual = "fixture-value-observed"
    case = {"name": "environment", "check": "env_var_equals",
            "params": {"name": variable, "expected": expected}}
    d.path.write_text(json.dumps({"name": "env evidence", "tests": [case]}))
    cmd = [d.runtime, "run", str(d.source / "main.kujo"), "run", str(d.path), "--json", "--output-dir", "out"]
    for observation, status in ((actual, 1), (expected, 0)):
        run = subprocess.run(cmd, cwd=d.cwd, env={**os.environ, variable: observation},
                             capture_output=True, text=True, timeout=35)
        assert run.returncode == status
        check = json.loads(run.stdout)["data"]["test_results"][0]
        assert check["details"] == {"name": variable, "present": True}
        for payload in (run.stdout.encode(), *(p.read_bytes() for p in d.output.iterdir() if p.is_file())):
            assert expected.encode() not in payload and actual.encode() not in payload


def json_pointer_addresses_portable_artifacts(d):
    artifact = {"schema.version": {"media/type": ["ready"]}, "": None, "a[0]": 4,
                "m~n": {"~1": 7}, " leading ": False, "01": 9, "é🌍": True}
    (d.cwd / "observation.json").write_text(json.dumps(artifact, ensure_ascii=False))
    expected = [("", artifact), ("/schema.version/media~1type/0", "ready"), ("/", None),
                ("/a[0]", 4), ("/m~0n/~01", 7), ("/ leading ", False), ("/01", 9), ("/é🌍", True)]
    checks = []
    for check, source in (("json_value_equals", {"path": "observation.json"}),
                          ("command_stdout_json_path_equals", {"command": "cat observation.json"})):
        for pointer, value in expected:
            checks.append({"name": check + repr(pointer), "check": check,
                           "params": {**source, "json_pointer": pointer, "expected": value}})
    # An empty inline pointer can also compare a non-object JSON document.
    checks.append({"name": "whole inline array", "check": "json_value_equals",
                   "params": {"json": "[false,null]", "json_pointer": "", "expected": [False, None]}})
    run, data = d.run(checks, "--output-dir", "out")
    assert run.returncode == 0 and data["passed"] == len(checks), data.get("outcomes")
    assert [row["details"]["json_pointer"] for row in data["test_results"]] == [
        case["params"]["json_pointer"] for case in checks]
    assert d.cli("lint", str(d.path), "--json").returncode == 0


def json_pointer_rejects_invalid_selectors(d):
    malformed = [{"json_pointer": "~0"}, {"json_pointer": "/a~2"}, {"json_pointer": "/a~"},
                 {"json_pointer": None}, {"json_pointer": "#/a"}, {"json_pointer": "/a", "json_path": "a"}]
    checks = [{"name": str(i), "check": "command_stdout_json_path_equals",
               "params": {"command": "touch observed", "expected": True, **locator}}
              for i, locator in enumerate(malformed)]
    run, data = d.run(checks, "--output-dir", "out")
    assert run.returncode == 2 and data["outcomes"]["invalid_input"] == len(checks)
    assert not (d.cwd / "observed").exists()
    lint = d.cli("lint", str(d.path), "--json")
    assert lint.returncode == 1 and "json_pointer" in lint.stdout
    checks = [{"name": pointer, "check": "json_value_equals",
               "params": {"json": '{"items":[true]}', "json_pointer": pointer, "expected": True}}
              for pointer in ("/items/00", "/items/-", "/items/18446744073709551616", "/items/2", "/absent")]
    run, data = d.run(checks, "--output-dir", "out")
    assert run.returncode == 1 and data["outcomes"]["failed"] == len(checks)



def json_presence_distinguishes_null_absence_and_bad_traversal(d):
    document = '{"records":{"present":null,"flag":false},"items":[null],"scalar":10}'
    (d.cwd / "observation.json").write_text(document)
    selectors = [
        ({"json_pointer": "/records/present"}, True, "passed"),
        ({"json_path": "records.flag"}, True, "passed"),
        ({"json_pointer": "/records/present"}, False, "failed"),
        ({"json_pointer": "/records/absent"}, False, "passed"),
        ({"json_path": "records.absent"}, True, "failed"),
        ({"json_path": "items[1]"}, False, "passed"),
        ({"json_pointer": "/items/01"}, False, "failed"),
        ({"json_pointer": "/scalar/child"}, False, "failed"),
        ({"json_pointer": "/missing_parent/child"}, False, "failed"),
        ({"json_pointer": ""}, True, "passed"),
    ]
    checks = []
    for check, source in (("json_value_equals", {"path": "observation.json"}),
                          ("command_stdout_json_path_equals", {"command": "cat observation.json"})):
        for i, (locator, expected, _) in enumerate(selectors):
            checks.append({"name": f"{check} {i}", "check": check,
                           "params": {**source, **locator, "expected_present": expected}})
    run, data = d.run(checks, "--output-dir", "out")
    assert run.returncode == 1
    rows = data["test_results"]
    assert [r["outcome"] for r in rows] == [x[2] for x in selectors] * 2
    assert rows[0]["details"]["present"] is True and rows[3]["details"]["present"] is False
    assert all("actual" not in r["details"] and "expected" not in r["details"] for r in rows)
    assert d.cli("lint", str(d.path), "--json").returncode == 0
    for body, assertion, status in ((document, {"expected_present": True, "expected_type": "null"}, 0),
                                    (document, {"expected_present": True, "expected_type": "string"}, 1),
                                    ("{", {"expected_present": False}, 1)):
        check = {"name": "presence", "check": "json_value_equals",
                 "params": {"json": body, "json_pointer": "/records/present", **assertion}}
        assert d.run([check], "--output-dir", "out")[0].returncode == status


def json_presence_rejects_conflicting_expectations(d):
    invalid = [
        {"expected_present": "true"}, {"expected_present": None},
        {"expected_present": False, "expected": None},
        {"expected_present": False, "expected_type": "null"},
        {"expected_present": False, "tolerance": 0},
    ]
    checks = [{"name": str(i), "check": "command_stdout_json_path_equals",
               "params": {"command": "touch unexpected", "json_pointer": "/value", **params}}
              for i, params in enumerate(invalid)]
    run, data = d.run(checks, "--output-dir", "out")
    assert run.returncode == 2 and data["outcomes"]["invalid_input"] == len(checks)
    assert not (d.cwd / "unexpected").exists()
    assert d.cli("lint", str(d.path), "--json").returncode == 1


def dotted_json_selector_keeps_key_whitespace(d):
    document = json.dumps({"root": {" key ": {"value": "padded"}, "key": {"value": "plain"}}})
    checks = [{"name": name, "check": "json_value_equals",
               "params": {"json": document, "json_path": locator, "expected": expected}}
              for name, locator, expected in (
                  ("padded", "root. key .value", "padded"),
                  ("plain", "root.key.value", "plain"),
                  ("false positive control", "root. key .value", "plain"),
              )]
    run, data = d.run(checks, "--output-dir", "out")
    assert run.returncode == 1
    assert [r["outcome"] for r in data["test_results"]] == ["passed", "passed", "failed"]
    key = "é🌍" * 512
    check = {"name": "long Unicode selector", "check": "json_value_equals",
             "params": {"json": json.dumps({"root": {key: [True]}}),
                        "json_path": f"root.{key}[0]", "expected": True}}
    assert d.run([check], "--output-dir", "out")[0].returncode == 0


def json_value_evidence_can_be_withheld(d):
    actual = "synthetic-observed-value"
    mismatch = "synthetic-expected-value"
    (d.cwd / "observation.json").write_text(json.dumps({"result": actual}))
    checks = []
    for check, source in (("json_value_equals", {"path": "observation.json"}),
                          ("command_stdout_json_path_equals", {"command": f"cat observation.json # {actual}"})):
        for value in (actual, mismatch):
            checks.append({"name": str(len(checks)), "check": check,
                           "params": {**source, "json_path": "result", "expected": value, "redact_values": True}})
    run, data = d.run(checks, "--output-dir", "out")
    assert run.returncode == 1
    assert [r["outcome"] for r in data["test_results"]] == ["passed", "failed", "passed", "failed"]
    assert all(r["details"]["values_redacted"] and "actual" not in r["details"] and
               "expected" not in r["details"] for r in data["test_results"])
    for payload in (run.stdout.encode(), *(p.read_bytes() for p in d.output.iterdir() if p.is_file())):
        assert actual.encode() not in payload and mismatch.encode() not in payload
    checks[-1]["params"]["redact_values"] = "true"
    run, data = d.run(checks[-1:], "--output-dir", "out")
    assert run.returncode == 2 and data["outcomes"]["invalid_input"] == 1


def invalid_artifact_definitions_are_classified(d):
    invalid = [("file_exists", {}), ("file_size_less_than", {"bytes": 4}),
               ("two_files_equal", {"path_a": "a"}),
               ("json_matches_shape", {}), ("json_value_equals", {"json_path": "v", "expected": 1}),
               ("stdout_json_matches_shape", {})]
    checks = [{"name": check, "check": check, "params": params} for check, params in invalid]
    run, data = d.run(checks, "--output-dir", "out")
    assert run.returncode == 2 and data["outcomes"]["invalid_input"] == len(checks), data["outcomes"]
    lint = d.cli("lint", str(d.path), "--json")
    assert lint.returncode == 1
    for code in ("CFG_TEST_FILE_PATH_REQUIRED", "CFG_TEST_JSON_SOURCE_REQUIRED", "CFG_TEST_COMMAND_REQUIRED"):
        assert code in lint.stdout


def diagnostics_do_not_change_assertion_outcomes(d):
    (d.cwd / "observation.json").write_text(json.dumps({"result": "Command timed out"}))
    checks = [
        {"name": "file mismatch", "check": "json_value_equals",
         "params": {"path": "observation.json", "json_path": "result", "expected": "ready"}},
        {"name": "stdout mismatch", "check": "command_stdout_json_path_equals",
         "params": {"command": "cat observation.json", "json_path": "result", "expected": "ready"}},
        {"name": "missing key", "check": "json_matches_shape",
         "params": {"path": "observation.json", "required_keys": ["File not found: metadata"]}},
        {"name": "glob mismatch", "check": "file_matches_glob",
         "params": {"path": "observation.json", "pattern": "*File not found: metadata"}},
        {"name": "file presence unaffirmed", "check": "file_exists",
         "params": {"path": "Command timed out"}},
    ]
    run, data = d.run(checks, "--output-dir", "out")
    assert run.returncode == 1 and data["outcomes"]["failed"] == len(checks), data["outcomes"]
    checks = [{"name": "missing observation", "check": "file_contains",
               "params": {"path": "Command timed out", "expected": "marker"}}]
    run, data = d.run(checks, "--output-dir", "out")
    assert run.returncode == 2 and data["outcomes"]["evaluator_error"] == 1, data["outcomes"]



def redaction_policy_rejects_invalid_patterns(d):
    check = process_case("command_succeeds", "touch command-marker")
    scopes = [
        ({"redact_output_patterns": ["recognizable-config-marker("]}, {}, "redact_output_patterns[0]"),
        ({"policy_stage_overlays": {"release": {"redact_output_patterns": [17]}}}, {},
         "policy_stage_overlays.release.redact_output_patterns"),
        ({}, {"redact_output_patterns": ["recognizable-config-marker("]}, "tests[0].params.redact_output_patterns[0]"),
        ({"redact_output_patterns": {"pattern": "recognizable-config-marker"}}, {}, "redact_output_patterns"),
    ]
    for settings, params, location in scopes:
        candidate = {**check, "params": {**check["params"], **params}}
        run, _ = d.run([candidate], "--output-dir", "out", setup="touch setup-marker", **settings)
        assert run.returncode == 2 and location in json.loads(run.stdout)["error"], run.stdout[:250]
        lint = d.cli("lint", str(d.path), "--json")
        assert lint.returncode == 1 and location in lint.stdout
        assert "recognizable-config-marker" not in (run.stdout + run.stderr + lint.stdout)
        assert not any((d.cwd / name).exists() for name in ("setup-marker", "command-marker", "out"))

    checks = [
        process_case("output_contains", "printf observed-private-placeholder", expected="REDACTED"),
        {**process_case("output_contains", "printf public-placeholder", expected="public-placeholder"),
         "name": "valid nonmatch"}
    ]
    run, data = d.run(checks, "--output-dir", "out",
                      redact_output_patterns=["^observed-private-placeholder$"])
    assert run.returncode == 0 and data["outcomes"]["passed"] == 2


def regular_expression_failure_has_typed_outcome(d):
    (d.cwd / "fixture").write_text("actual")
    checks = [{"name": name, "check": "file_matches_regex", "params": {"path": "fixture", "pattern": pattern}}
              for name, pattern in (("invalid", "["), ("nonmatch", "^missing$"), ("match", "^actual$"))]
    run, data = d.run(checks, "--output-dir", "out")
    assert run.returncode == 2
    assert [row["outcome"] for row in data["test_results"]] == ["invalid_input", "failed", "passed"]

def structured_stdout_survives_evidence_redaction(d):
    observed = "fixture-value-observed"
    different = "fixture-value-expected"
    (d.cwd / "observation.json").write_text(json.dumps({"token": observed, "result": "complete"}))
    values = {"command": "cat observation.json", "json_path": "token", "expected": observed}
    cases = [
        {"name": "shape", "check": "stdout_json_matches_shape",
         "params": {"command": "cat observation.json", "required_keys": ["result"]}},
        {"name": "matching value", "check": "command_stdout_json_path_equals", "params": values},
        {"name": "nonmatching value", "check": "command_stdout_json_path_equals",
         "params": {**values, "expected": different}},
    ]
    run, data = d.run(cases, "--output-dir", "out")
    assert run.returncode == 1
    assert [row["outcome"] for row in data["test_results"]] == ["passed", "passed", "failed"]
    for row in data["test_results"][1:]:
        assert row["details"]["values_redacted"] is True
        assert "actual" not in row["details"] and "expected" not in row["details"]
    for payload in (run.stdout.encode(), *(p.read_bytes() for p in d.output.iterdir() if p.is_file())):
        assert observed.encode() not in payload and different.encode() not in payload
    (d.cwd / "observation.json").write_text(json.dumps({"result": observed}))
    values["json_path"] = "result"
    run, data = d.run(cases[:2], "--output-dir", "out", redact_output_patterns=[observed],
                      redaction_audit_mode=True)
    assert run.returncode == 0 and data["passed"] == 2
    assert all(row["details"]["redaction_hits"] > 0 for row in data["test_results"])
    assert observed.encode() not in run.stdout.encode()
    assert all(observed.encode() not in p.read_bytes() for p in d.output.iterdir() if p.is_file())

def typed_json_shape_checks_file_inline_and_command(d):
    observed = {"id": 2, "": None, "enabled": False, "score": 0.25,
                "object": {}, "items": [], "message": "private-observation"}
    (d.cwd / "shape.json").write_text(json.dumps(observed))
    required_types = {"id": "int", "": "null", "enabled": "boolean",
                      "score": "number", "object": "object", "items": "array", "message": "string"}

    typed = {"required_keys": ["id"], "required_types": required_types, "allow_extra_keys": False}
    checks = [
        {"name": "file", "check": "json_matches_shape", "params": {"path": "shape.json", **typed}},
        {"name": "inline", "check": "json_matches_shape", "params": {
            "json": json.dumps({"id": "2", "extra": None}), "required_keys": ["id"],
            "required_types": {"id": "int", "expected": "null"}, "allow_extra_keys": False}},
        {"name": "command", "check": "stdout_json_matches_shape", "params": {
            "command": "cat shape.json", "required_types": {"enabled": "string"}}},
        {"name": "closed shape", "check": "stdout_json_matches_shape",
         "params": {"command": "printf '{}'", "allow_extra_keys": False}},
        {"name": "closed shape requires object", "check": "stdout_json_matches_shape",
         "params": {"command": "printf '[]'", "allow_extra_keys": False}},
        {"name": "legacy parse-only", "check": "stdout_json_matches_shape",
         "params": {"command": "printf '[]'"}},
        {"name": "inline extra only", "check": "json_matches_shape",
         "params": {"json": '{"extra":1}', "allow_extra_keys": False}},
        {"name": "stdout extra only", "check": "stdout_json_matches_shape",
         "params": {"command": "cat shape.json", "required_types": {"id": "int"}, "allow_extra_keys": False}},
    ]
    run, data = d.run(checks, "--output-dir", "out", redact_output_patterns=["private-observation"],
                      redaction_audit_mode=True)
    rows = data["test_results"]
    assert run.returncode == 1 and [row["outcome"] for row in rows] == [
        "passed", "failed", "failed", "passed", "failed", "passed", "failed", "failed"]
    assert rows[0]["details"]["required_types"] == required_types
    mismatch = rows[1]["details"]
    assert mismatch["missing_keys"] == ["expected"] and mismatch["extra_keys"] == ["extra"]
    assert mismatch["type_mismatches"] == [{"key": "id", "expected_type": "int", "actual_type": "string"}]
    command = rows[2]["details"]
    assert command["stdout_redacted"] and command["redaction_hits"] > 0
    assert command["type_mismatches"] == [{"key": "enabled", "expected_type": "string", "actual_type": "bool"}]
    assert rows[4]["details"]["actual_type"] == "array"
    assert rows[6]["details"]["extra_keys"] == ["extra"]
    assert set(rows[7]["details"]["extra_keys"]) == observed.keys() - {"id"}
    assert "private-observation" not in run.stdout


def json_shape_rejects_invalid_oracle_before_observation(d):
    for bad, field in (({"required_types": {"id": "typo"}}, "required_types"),
                       ({"required_types": []}, "required_types"),
                       ({"allow_extra_keys": "false"}, "allow_extra_keys")):
        case = {"name": "invalid", "check": "stdout_json_matches_shape", "params": {
            "command": "touch marker && printf '{}'", **bad}}
        run, data = d.run([case], "--output-dir", "out")
        assert run.returncode == 2 and data["test_results"][0]["outcome"] == "invalid_input"
        assert not (d.cwd / "marker").exists()
        lint = d.cli("lint", str(d.path), "--json")
        assert lint.returncode == 1
        diagnostic = json.loads(lint.stdout)["data"]["diagnostics"][0]
        assert diagnostic["location"] == f"tests[0].params.{field}"


def json_shape_preserves_command_diagnostics_on_non_object(d):
    case = {"name": "shape", "check": "stdout_json_matches_shape", "params": {
        "command": "printf '[\"private-marker\"]'", "required_keys": ["id"]}}
    run, data = d.run([case], "--output-dir", "out", redact_output_patterns=["private-marker"],
                      redaction_audit_mode=True)
    assert run.returncode == 1
    details = data["test_results"][0]["details"]
    assert details["actual_type"] == "array" and details["required_keys"] == ["id"]
    assert details["stdout_redacted"] and details["redaction_hits"] > 0
    assert "private-marker" not in run.stdout


def json_assertions_distinguish_missing_evidence(d):
    checks = [
        {"name": "shape path", "check": "json_matches_shape", "params": {"path": "absent.json"}},
        {"name": "value source", "check": "json_value_equals", "params": {"json_path": "yes", "expected": True}},
        {"name": "shape source", "check": "json_matches_shape", "params": {}},
        {"name": "bad shape", "check": "json_matches_shape", "params": {"json": "{}", "shape": ", ,"}},
        {"name": "malformed candidate", "check": "json_matches_shape", "params": {"json": "{"}},
        {"name": "valid schema", "check": "json_matches_shape", "params": {"json": '{"id":1}', "shape": " , id, "}},
    ]
    run, data = d.run(checks, "--output-dir", "out")
    assert run.returncode == 2
    assert [row["outcome"] for row in data["test_results"]] == [
        "evaluator_error", "invalid_input", "invalid_input", "invalid_input", "failed", "passed"]
    d.path.write_text(json.dumps({"name": "invalid shape", "tests": checks[3:4]}))
    lint = d.cli("lint", str(d.path), "--json")
    assert lint.returncode == 1 and "CFG_TEST_SHAPE" in lint.stdout

def glob_preserves_literal_metacharacters(d):
    literal = r"[a].(x){y}+z^$|\!"
    pattern = "begin***é?" + literal + "end"
    (d.cwd / "glob.txt").write_text("begin\né😀" + literal + "end")
    cases = [
        {"name": "multiline file", "check": "file_matches_glob",
         "params": {"path": "glob.txt", "pattern": pattern}},
        {"name": "multiline stdout", "check": "output_matches_glob",
         "params": {"command": "cat glob.txt", "pattern": pattern}},
        {"name": "literal dot", "check": "file_matches_glob",
         "params": {"path": "glob.txt", "pattern": pattern.replace(".", "q")}},
        {"name": "full match", "check": "file_matches_glob",
         "params": {"path": "glob.txt", "pattern": pattern + "!"}},
    ]
    run, data = d.run(cases, "--output-dir", "out")
    assert run.returncode == 1
    assert [row["outcome"] for row in data["test_results"]] == ["passed", "passed", "failed", "failed"]

def reject_malformed_exit_status(d):
    check = {"name": "exit", "check": "exit_code_equals", "params": {"command": "touch marker", "expected": "zero"}}
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 2 and data["outcomes"]["invalid_input"] == 1
    assert not (d.cwd / "marker").exists()
    check["params"].update(expected="3", command="exit 3")
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 0 and data["passed"] == 1


def snapshot_update_preserves_read_order(d):
    folder = d.cwd / "snapshots"
    folder.mkdir()
    snapshot = folder / "state.snap"
    checks = [
        {"name": "update", "check": "snapshot_matches", "params": {"name": "state", "content": "fresh"}},
        {"name": "observe", "check": "file_contains", "params": {"path": "snapshots/state.snap", "expected": "fresh"}},
    ]
    for flags, update in ((("--update-snapshots",), False), ((), True)):
        snapshot.write_text("old")
        checks[0]["params"]["update"] = update
        result, data = d.run(checks, "--parallel-workers", "4", "--output-dir", "out", *flags)
        assert result.returncode == 0 and data["passed"] == 2
        assert data["cache_metric_hits"] == 0 and snapshot.read_text() == "fresh"


def mixed_prefetch_respects_selection(d):
    selected = d.cwd / "selected.json"
    data = '{"value":"é🌍"}'.encode()
    selected.write_bytes(data)
    (d.cwd / "excluded.json").write_text('{"value":"unselected"}')
    checks = [
        {"name": "selected", "check": "json_value_equals",
         "params": {"path": selected.name, "json_path": "value", "expected": "é🌍"}},
        {"name": "excluded", "check": "json_value_equals",
         "params": {"path": "excluded.json", "json_path": "value", "expected": "unselected"}},
    ]
    result, run = d.run(checks, "--parallel-workers", "4", "--filter", "selected", "--output-dir", "out")
    assert result.returncode == 0 and run["passed"] == run["skipped"] == 1
    assert run["cache_metric_unique_files"] == run["cache_metric_hits"] == 1
    assert run["cache_metric_bytes_reused"] == len(data)
    result, guarded = d.run(checks, "--parallel-workers", "4", "--filter", "selected", "--output-dir", "out",
                            allowed_paths=[selected.name])
    assert result.returncode == 0 and guarded["cache_metric_unique_files"] == 0


def prefetch_budget_falls_back_to_reads(d):
    checks = []
    for index in range(5):
        name = f"input-{index}"
        with (d.cwd / name).open("wb") as handle:
            handle.write(b"marker")
            handle.truncate(7 * 1024 * 1024)
        checks.append({"name": name, "check": "file_contains", "params": {"path": name, "expected": "marker"}})
    for mixed in (False, True):
        suite = checks + [{"name": "mixed", "check": "json_value_equals",
                           "params": {"json": '{"v":1}', "json_path": "v", "expected": 1}}] if mixed else checks
        result, data = d.run(suite, "--parallel-workers", "4", "--output-dir", "out")
        assert result.returncode == 0 and data["passed"] == len(suite)
        assert data["cache_metric_hits"] == 4 and data["cache_metric_misses"] == 1
        assert data["cache_metric_bytes_reused"] == 28 * 1024 * 1024


def watch_rejects_invalid_bounds(d):
    d.path.write_text(json.dumps({"name": "initial", "tests": [file_case("control")]}))
    for flags in (("--max-loops", "1", "--poll-ms", "oops"),
                  ("--max-loops", "oops", "--poll-ms", "0"),
                  ("--max-loops", "0", "--poll-ms", "0")):
        result = d.cli("watch", str(d.path), *flags)
        assert result.returncode == 2 and json.loads(result.stdout)["ok"] is False
        assert not d.output.exists()
    result = d.cli("watch", str(d.path), "--poll-ms", "0", "--max-loops", "1")
    assert result.returncode == 0


def authoring_rejects_invalid_dependencies(d):
    dependency_cases = [
        [file_case("dependent", depends_on="control"), file_case("control")],
        [file_case("dependent", depends_on=["missing"])],
        [file_case("one", depends_on=["two"]), file_case("two", depends_on=["one"])],
    ]
    for checks in dependency_cases:
        d.path.write_text(json.dumps({"name": "graph", "tests": checks}))
        lint = d.cli("lint", str(d.path), "--json")
        assert lint.returncode == 1 and "dependenc" in lint.stdout.lower(), lint.stdout
        run = d.cli("run", str(d.path), "--dry-run", "--json", "--output-dir", "out")
        assert run.returncode == 2 and "dependenc" in json.loads(run.stdout)["error"].lower()
        d.path.write_text(json.dumps(checks))
        imported = d.cli("init", "--from", str(d.path))
        assert imported.returncode == 1 and "dependenc" in json.loads(imported.stdout)["error"].lower()
        assert not (d.cwd / "eval.json").exists() and not d.output.exists()

    checks = [file_case("dependent", depends_on=["control"]), file_case("control")]
    d.path.write_text(json.dumps(checks))
    assert d.cli("init", "--from", str(d.path), "--output-dir", "custom-out",
                 "--snapshot-dir", "custom-snapshots").returncode == 0
    imported = json.loads((d.cwd / "eval.json").read_text())
    assert (imported["output_dir"], imported["snapshot_dir"]) == ("custom-out", "custom-snapshots")
    assert d.cli("lint", "--json").returncode == 0
    plan = d.cli("run", "--dry-run", "--json", "--output-dir", "out")
    assert json.loads(plan.stdout)["data"]["test_names"] == ["control", "dependent"]


def init_keeps_admitted_definitions(d):
    target = d.cwd / "eval.json"
    preserved = b'{"name":"original","tests":[{"name":"first","check":"file_exists"}]}'
    target.write_bytes(preserved)
    run = d.cli("init", "--template", "missing")
    assert run.returncode == 1 and "Unknown template" in json.loads(run.stdout)["error"]
    assert target.read_bytes() == preserved
    cases = [file_case("near limit")]
    cases[0]["params"]["note"] = ""
    cases[0]["params"]["note"] = "x" * (1048576 - len(json.dumps(cases)) - 2)
    d.path.write_text(json.dumps(cases))
    assert d.path.stat().st_size < 1048576
    reject = d.cli("init", "--from", str(d.path))
    assert reject.returncode == 1 and "maximum size" in json.loads(reject.stdout)["error"]
    assert target.read_bytes() == preserved

    sources = [("--from", str(d.path), "--from-scout", str(d.path)),
               ("--from", str(d.path), "--template", "cli")]
    for args in sources:
        reject = d.cli("init", *args)
        assert reject.returncode == 1 and "cannot be used with" in json.loads(reject.stdout)["error"]
        assert target.read_bytes() == preserved

    (d.cwd / "snapshots").mkdir()
    placeholder = d.cwd / "snapshots/.gitkeep"
    placeholder.write_bytes(b"operator content")
    existing = d.cli("init", "--template", "cli")
    assert existing.returncode == 1 and "already exists" in json.loads(existing.stdout)["error"]
    assert target.read_bytes() == preserved
    target.unlink()
    accepted = d.cli("init", "--template", "cli")
    assert accepted.returncode == 0 and d.cli("lint", "--json").returncode == 0
    assert placeholder.read_bytes() == b"operator content"
    assert not list(d.cwd.glob("*.pending-*"))
    d.path.write_text(json.dumps([file_case("replacement")]))
    replacement = d.cli("init", "--from", str(d.path))
    assert replacement.returncode == 0 and json.loads(target.read_text())["tests"][0]["name"] == "replacement"
    target.unlink()
    target.mkdir()
    blocked = d.cli("init", "--template", "cli")
    assert blocked.returncode == 1 and "Cannot publish" in json.loads(blocked.stdout)["error"]
    assert target.is_dir()


def watch_reports_initial_invalid_definition(d):
    for payload in ("{", json.dumps({"name": "cycle", "tests": [file_case("self", depends_on=["self"])]})):
        d.path.write_text(payload)
        process = d.cli("watch", str(d.path), "--poll-ms", "0", "--max-loops", "1", "--output-dir", "out")
        assert process.returncode == 2 and '"ok":false' in process.stdout
        assert not d.output.exists()

def watch_json_is_an_event_stream(d):
    flags = ("--json", "--output-dir", "out", "--poll-ms", "50", "--max-loops", "20")
    missing = d.cli("watch", str(d.path.with_name("absent.json")), *flags)
    assert missing.returncode == 1 and not json.loads(missing.stdout)["ok"]
    d.path.write_text("{")
    command = [d.runtime, "run", str(d.source / "main.kujo"), "watch", str(d.path), *flags]
    with subprocess.Popen(command, cwd=d.cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:
        try:
            initial = json.loads(process.stdout.readline())
            assert not initial["ok"] and "Invalid JSON" in initial["error"]
            replacement = d.cwd / "replacement.json"
            replacement.write_text(json.dumps({"name": "recovered", "tests": [file_case("control")]}))
            replacement.replace(d.path)
            out, err = process.communicate(timeout=15)
            assert process.returncode == 0, (out, err)
            rows = [json.loads(line) for line in out.splitlines()]
            assert len(rows) == 1 and rows[0]["data"]["gate"]["verdict"] == "pass"
            assert "Change detected" in err
        finally:
            if process.poll() is None:
                process.kill()

def retry_selects_transitive_prerequisites(d):
    checks = [file_case("dependent", False, depends_on=["middle"]),
              file_case("middle", depends_on=["root"]), file_case("root"), file_case("unrelated")]
    assert d.run(checks, "--output-dir", "out")[0].returncode == 1
    (d.cwd / "missing").touch()
    restricted, plan = d.run(checks, "--output-dir", "out", "--only-failed", "--dry-run", "--exclude", "root")
    assert restricted.returncode == 0 and plan["blocked_test_names"] == ["middle", "dependent"]
    assert plan["test_names"] == []
    result, data = d.run(checks, "--output-dir", "out", "--only-failed")
    assert result.returncode == 0
    assert [(r["name"], r["outcome"]) for r in data["test_results"]] == [
        ("root", "passed"), ("middle", "passed"), ("dependent", "passed"), ("unrelated", "skipped")]
    assert data["selection"]["only_failed_list"] == ["dependent"]
    assert data["selection"]["retry_prerequisite_names"] == ["root", "middle"]


def cohort_failed_names_are_unique(d):
    result, data = d.run([file_case("first", False), file_case("second", False)], "--output-dir", "out", "--repeat", "3")
    assert result.returncode == 1 and len(data["test_results"]) == 6
    assert json.loads(d.read("last_failures.json")) == ["first", "second"]


def empty_tag_list_is_not_all_cases(d):
    for option in ("--tags", "--skip-tags"):
        run, _ = d.run([file_case("control")], "--output-dir", "out", option, ", ,", setup="touch marker")
        assert run.returncode == 2 and option in json.loads(run.stdout)["error"]
        assert not (d.cwd / "marker").exists()
    run, data = d.run([file_case("control", tags=["ok"])], "--output-dir", "out", "--tags", ",ok,")
    assert run.returncode == 0 and data["passed"] == 1


def receipt_rejects_invalid_policy_and_case_types(d):
    assert d.run([file_case("control")], "--output-dir", "out")[0].returncode == 0
    original = d.read("last_run.json")
    receipt = json.loads(d.read("eval-receipt.json"))
    for key, value in (("minimum_execution_percent", -1), ("allow_retry_recovery", "yes"),
                       ("required_groups", False), ("requirement", "unknown"), ("groups", False),
                       ("definition_sha256", "g" * 64)):
        saved = json.loads(original)
        data = saved["data"]
        parent = data["test_results"][0] if key in ("requirement", "groups", "definition_sha256") else data["policy"]
        parent[key] = value
        verified = rewrite_bound_result(d, saved, receipt)
        assert verified.returncode == 2 and json.loads(verified.stdout)["ok"] is False, key


def receipt_reconciles_lifecycle_and_execution(d):
    assert d.run([file_case("control")], "--output-dir", "out", setup="true")[0].returncode == 0
    original = d.read("last_run.json")
    receipt = json.loads(d.read("eval-receipt.json"))
    for change in ("execution_errors", "cancelled", "lifecycle_phase", "lifecycle_exit"):
        saved = json.loads(original)
        data = saved["data"]
        if change == "execution_errors":
            data["execution_errors"] = 4
        elif change == "cancelled":
            data["cancelled"] = True
        elif change == "lifecycle_phase":
            data["lifecycle"][0]["phase"] = "unknown"
        else:
            data["lifecycle"][0]["exit_code"] = 4
        verified = rewrite_bound_result(d, saved, receipt)
        assert verified.returncode == 2 and json.loads(verified.stdout)["ok"] is False, change
    assert rewrite_bound_result(d, json.loads(original), receipt).returncode == 0


def receipt_reconciles_trial_execution_counters(d):
    assert d.run([file_case("control")], "--output-dir", "out", "--repeat", "2")[0].returncode == 0
    original = d.read("last_run.json")
    receipt = json.loads(d.read("eval-receipt.json"))
    for change in ("execution_errors", "passed", "cancelled"):
        saved = json.loads(original)
        data = saved["data"]
        data["trials"][0][change] = True if change == "cancelled" else 8
        if change == "cancelled":
            data["cancelled"] = True
        verified = rewrite_bound_result(d, saved, receipt)
        assert verified.returncode == 2 and json.loads(verified.stdout)["ok"] is False, change
    assert rewrite_bound_result(d, json.loads(original), receipt).returncode == 0


def literal_text_whitespace(d):
    (d.cwd / "present").write_text("compact")
    checks = [
        {"name": "file positive", "check": "file_contains", "params": {"path": "present", "expected": " compact"}},
        {"name": "file negative", "check": "file_does_not_contain", "params": {"path": "present", "expected": "compact "}},
        {"name": "stdout positive", "check": "output_contains", "params": {"command": "printf compact", "expected": " compact"}},
        {"name": "stdout negative", "check": "output_does_not_contain", "params": {"command": "printf compact", "expected": "compact "}},
        {"name": "newline", "check": "output_contains", "params": {"command": "echo compact", "expected": "\n"}},
    ]
    run, data = d.run(checks, "--output-dir", "out")
    assert run.returncode == 1
    assert [row["outcome"] for row in data["test_results"]] == ["failed", "passed", "failed", "passed", "passed"]


def file_patterns_match_exact_observation(d):
    (d.cwd / "present").write_text(" leading\n")
    checks = [
        {"name": "regex", "check": "file_matches_regex", "params": {"path": "present", "pattern": "^ leading\n$"}},
        {"name": "glob file", "check": "file_matches_glob", "params": {"path": "present", "pattern": " leading? "}},
        {"name": "glob stdout", "check": "output_matches_glob",
         "params": {"command": "printf ' leading\\n'", "pattern": " leading? "}},
    ]
    for workers in ("1", "4"):
        run, data = d.run(checks, "--output-dir", "out", "--parallel-workers", workers)
        assert run.returncode == 1
        assert [row["outcome"] for row in data["test_results"]] == ["passed", "failed", "failed"]
    file_only = checks[:2]
    run, data = d.run(file_only, "--output-dir", "out", "--parallel-workers", "4")
    assert run.returncode == 1 and data["test_results"][0]["outcome"] == "passed"


def reject_invalid_case_thresholds(d):
    check = {"name": "timing", "check": "command_timing_less_than",
             "params": {"command": "touch marker", "max_ms": "fast"}}
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 2 and data["outcomes"]["invalid_input"] == 1
    assert not (d.cwd / "marker").exists()
    for params in ({"expected": "unknown"}, {"comparison": "nonsense"}, {"expected": -1}):
        check = {"name": "lines", "check": "file_line_count", "params": {"path": "present", **params}}
        run, data = d.run([check], "--output-dir", "out")
        assert run.returncode == 2 and data["outcomes"]["invalid_input"] == 1
    check["params"] = {"path": "present", "expected": "2", "comparison": "equals"}
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 0 and data["test_results"][0]["details"]["line_count"] == 2


def strict_external_bytes_match_bound_artifact(d):
    input_digest = digest((d.cwd / "present").read_bytes())
    report = {"schema": "kujo.external-evaluator/v1", "input_sha256": input_digest,
              "evaluator": {"id": "offline", "version": "1", "kind": "deterministic"}, "verdict": "pass"}
    approved = json.dumps(report).encode()
    (d.cwd / "approved.json").write_bytes(approved)
    (d.cwd / "observed.json").write_bytes(approved)
    (d.cwd / "alternate.json").write_text(json.dumps({**report, "observations": {"wall_ms": 8}}))
    check = {"name": "bound artifact", "check": "external_result", "params": {
        "path": "observed.json", "input_sha256": input_digest, "evaluator_id": "offline", "evaluator_version": "1"}}
    opts = identity(d, [{"path": "observed.json", "kind": "immutable", "sha256": digest(approved)}])
    run, data = d.run([check], "--output-dir", "out", *opts, acceptance={"mode": "strict"},
                      before_each="cp alternate.json observed.json", after_each="cp approved.json observed.json")
    assert run.returncode == 2 and data["outcomes"]["invalid_input"] == 1
    assert (d.cwd / "observed.json").read_bytes() == approved
    run, data = d.run([check], "--output-dir", "positive", *opts, acceptance={"mode": "strict"})
    assert run.returncode == 0 and data["passed"] == 1


def external_oracle_enforces_opt_in_and_optional_fields(d):
    input_digest = digest((d.cwd / "present").read_bytes())
    check = {"name": "offline oracle", "check": "external_result", "params": {
        "path": "observed.json", "input_sha256": input_digest, "evaluator_id": "offline", "evaluator_version": "1",
        "oracle_kind": "human", "allow_judgment": "true"}}
    oracle = {"id": "offline", "version": "1", "kind": "human", "rubric_sha256": digest(b"rubric")}
    artifact = {"schema": "kujo.external-evaluator/v1", "input_sha256": input_digest, "evaluator": oracle, "verdict": "pass"}
    (d.cwd / "observed.json").write_text(json.dumps(artifact))
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 2 and data["outcomes"]["invalid_input"] == 1
    check["params"]["allow_judgment"] = True
    for field, malformed in (("provider", 7), ("model", ""), ("rubric_sha256", "not-a-digest")):
        (d.cwd / "observed.json").write_text(json.dumps({**artifact, "evaluator": {**oracle, field: malformed}}))
        run, data = d.run([check], "--output-dir", "out")
        assert run.returncode == 2 and data["outcomes"]["invalid_input"] == 1
    (d.cwd / "observed.json").write_text(json.dumps(artifact))
    run, data = d.run([check], "--output-dir", "out")
    assert run.returncode == 0 and data["passed"] == 1


def http_checks_distinguish_oracle_and_transport_errors(d):
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    requests = []
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            if self.path == "/disconnect":
                # The listening server accepts the request and closes the
                # connection without a response on every supported OS.
                self.close_connection = True
                return
            body = b" exact body "
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def log_message(self, *_):
            pass

    def run(phase, checks):
        d.path.write_text(json.dumps({"name": "local HTTP", "tests": checks}))
        command = [d.runtime, "run", str(d.source / "main.kujo"), "run", str(d.path), "--json", "--output-dir", "out"]
        env = {**os.environ, "KUJO_ALLOW_PRIVATE_NETWORK_DESTINATIONS": "1",
               "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}
        try:
            result = subprocess.run(command, cwd=d.cwd, env=env, capture_output=True, text=True, timeout=35)
        except subprocess.TimeoutExpired as exc:
            raise AssertionError(f"HTTP qualification timed out during {phase}; observed requests: {requests}") from exc
        return result.returncode, json.loads(result.stdout)["data"]

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/fixture"
            cases = [{"name": "status", "check": "http_status", "params": {"url": url, "expected_status": "ok"}},
                     {"name": "body", "check": "http_body_contains",
                      "params": {"url": url, "expected_status": 0, "expected": "body"}}]
            status, data = run("invalid definitions", cases)
            assert status == 2 and data["outcomes"]["invalid_input"] == 2 and requests == []
            cases[1]["params"].update(expected_status="200", expected=" exact body ")
            status, data = run("positive body check", cases[1:])
            assert status == 0 and data["passed"] == 1 and requests == ["/fixture"]
            cases[1]["params"]["expected"] = "  exact body "
            status, data = run("negative body check", cases[1:])
            assert status == 1 and data["failed"] == 1
            cases[0]["params"].update(url=url.replace("/fixture", "/disconnect"), expected_status=200)
            status, data = run("disconnected response", cases[:1])
            assert status == 2 and data["outcomes"]["evaluator_error"] == 1
            assert requests[-1] == "/disconnect"
        finally:
            server.shutdown()
            worker.join(timeout=3)


CHECKS = [passing, mixed, mixed_skip, all_skip, filtered, empty, setup, teardown,
          stopped, repeats, retries, swapped, all_fail, dry_plan, missing_executable,
          interrupted_command, duplicate, strict_exclusions, missing_group, freshness,
          signed_digest, external_report, model_output, baseline, incompatible_subjects, non_kujo_behavior,
          independent_release, interrupted_run, symlink_and_binary, missing_input, lifecycle_prefetch,
          file_path_parity, minimum_trials, strict_negative_absence, concurrent_publication, subjective_oracle,
          coherent_report_publication, safe_report_cache, manifest_completeness, frozen_cli_trials, receipt_semantics,
          dependency_order, retry_suite_binding, cohort_projection, watch_resume,
          baseline_archive_integrity, reject_non_run_inputs, compare_execution_controls, retry_case_identity,
          junit_character_roundtrip, tap_case_labels, interchange_missing_case_evidence,
          interchange_preserves_failed_acceptance_gate,
          markdown_table_boundaries, html_escaped_case_details, report_format_validation,
          clean_machine_report_stdout, incremental_renderer_version,
          cached_receipt_binding, receipt_aggregate_consistency, receipt_cohort_consistency,
          receipt_attempt_consistency, directory_tree_evidence, directory_file_count,
          json_numeric_type_evidence, json_oracle_definition_evidence, cached_machine_summary,
          cached_report_manifest_integrity, compact_execution_rate, snapshot_literal_bytes,
          snapshot_requires_successful_producer, strict_snapshot_update_modes, snapshot_empty_line_diff,
          snapshot_missing_oracle, snapshot_file_input, command_unavailable_status,
          command_timing_requires_success, command_truncated_stdout, command_signal_state,
          command_length_limit_bytes, file_byte_thresholds, invalid_file_threshold,
          binary_file_comparison, bounded_file_diagnostics, existence_batch_parity, mixed_scheduler_order,
          cli_rejects_ambiguous_flags, invalid_policy_environment, explicit_import_errors, watch_empty_and_missing,
          compare_rejects_inconsistent_observations, comparable_trial_provenance, keep_unreadable_history, cached_report_selection,
          byte_diff_and_completion, export_command_selection, preserve_unowned_backups,
          reject_invalid_context_options, receipt_identity_structure, manifest_binds_receipt,
          cached_projection_integrity, reject_inconsistent_cached_projection, numeric_tolerance_parity, summary_channel_preserves_control_inputs,
          reject_non_baseline_replacement, manifest_rejects_path_aliases,
          partial_stage_inherits_settings, malformed_policy_overlays, invalid_execution_budgets,
          dry_plan_blocks_unavailable_dependencies, cleanup_controls_dependencies_and_stop,
          teardown_cancellation_ends_cohort, json_shape_rejects_invalid_key_spec,
          environment_values_are_exact, reject_malformed_exit_status, snapshot_update_preserves_read_order,
          mixed_prefetch_respects_selection, prefetch_budget_falls_back_to_reads, watch_rejects_invalid_bounds,
          retry_selects_transitive_prerequisites, cohort_failed_names_are_unique, empty_tag_list_is_not_all_cases,
          receipt_rejects_invalid_policy_and_case_types, receipt_reconciles_lifecycle_and_execution,
          receipt_reconciles_trial_execution_counters,
          literal_text_whitespace, file_patterns_match_exact_observation, reject_invalid_case_thresholds,
          strict_external_bytes_match_bound_artifact, external_oracle_enforces_opt_in_and_optional_fields,
          http_checks_distinguish_oracle_and_transport_errors, snapshot_update_rejects_name_aliases,
          history_view_modes_are_explicit, history_preview_reports_verdicts_and_recent_entries,
          history_view_and_append_verify_retained_checksums, file_line_count_preserves_records,
          authoring_rejects_invalid_dependencies, init_keeps_admitted_definitions, watch_reports_initial_invalid_definition,
          watch_json_is_an_event_stream, acceptance_rejects_unknown_fields,
          required_groups_count_cases_once, dry_plan_applies_guardrails,
          public_suite_api_enforces_minimum_trials, comparison_respects_execution_workers,
          comparison_respects_unverified_bound_evidence, comparison_reconciles_matching_suite_definitions,
          comparison_explains_additional_context_changes, comparison_preserves_inconclusive_gate,
          comparison_does_not_infer_unrecorded_gates, comparison_explains_all_context_changes,
          comparison_summary_keeps_case_counts,
          environment_assertions_keep_values_private,
          structured_stdout_survives_evidence_redaction, typed_json_shape_checks_file_inline_and_command,
          json_shape_rejects_invalid_oracle_before_observation, json_shape_preserves_command_diagnostics_on_non_object,
          json_assertions_distinguish_missing_evidence,
          glob_preserves_literal_metacharacters, json_pointer_addresses_portable_artifacts,
          json_pointer_rejects_invalid_selectors, json_value_evidence_can_be_withheld,
          json_presence_distinguishes_null_absence_and_bad_traversal, json_presence_rejects_conflicting_expectations,
          dotted_json_selector_keeps_key_whitespace,
          invalid_artifact_definitions_are_classified, diagnostics_do_not_change_assertion_outcomes,
          command_policy_token_whitespace, redaction_policy_rejects_invalid_patterns,
          regular_expression_failure_has_typed_outcome, directory_change_expectations,
          directory_pattern_is_literal, artifact_inspection_json, export_preserves_source,
          dry_plan_explains_selection_and_coverage, dry_plan_checks_strict_admission_without_running]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kujo", default=os.environ.get("KUJO_BIN", "kujo"))
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--source-root", type=Path, default=ROOT)
    parser.add_argument("--only", action="append", choices=[test.__name__ for test in CHECKS])
    args = parser.parse_args()
    source = args.source_root.resolve()
    runtime = shutil.which(args.kujo)
    if not runtime:
        parser.error("Kujo runtime is unavailable")
    results = []
    for check in CHECKS:
        if args.only and check.__name__ not in args.only:
            continue
        with tempfile.TemporaryDirectory(prefix="eval-qualify-") as directory:
            try:
                check(Driver(runtime, Path(directory), source))
            except (AssertionError, LookupError, ValueError, OSError, subprocess.TimeoutExpired, ElementTree.ParseError) as exc:
                results.append({"fixture": check.__name__, "passed": False,
                                "diagnostic": type(exc).__name__ + " " + str(exc)})
            else:
                results.append({"fixture": check.__name__, "passed": True})
    tracked = subprocess.run(["git", "-C", str(source), "rev-parse", "HEAD"], capture_output=True, text=True)
    receipt = {"revision": tracked.stdout.strip() if tracked.returncode == 0 else None,
               "source_digest": digest(b"".join(path.read_bytes() for path in
                   [source / "main.kujo", *sorted((source / "src").glob("*.kujo"))])),
               "working_tree_dirty": bool(subprocess.check_output(["git", "-C", str(source), "status", "--porcelain"]))
               if tracked.returncode == 0 else None,
               "runtime": subprocess.check_output([runtime, "--version"], text=True).strip(),
               "results": results}
    print(json.dumps(receipt, indent=2))
    if args.receipt:
        args.receipt.write_text(json.dumps(receipt, indent=2) + "\n")
    return int(any(not item["passed"] for item in results))

if __name__ == "__main__":
    raise SystemExit(main())
