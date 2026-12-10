#!/usr/bin/env python3
"""Compare report rendering, case planning, and backup retention across Eval revisions."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
import shutil
from statistics import median
import subprocess
import tempfile
from time import perf_counter
from xml.etree import ElementTree

from cli_latency_benchmark import invoke, source_digest

FORMATS = ("html", "junit", "tap", "ndjson")
STATES = ("passed", "failed", "skipped", "evaluator_error")
ROWS = 800
MIXED_CASES = 401
BACKUPS = 120
WORKLOADS = (*FORMATS, "mixed", "retry_plan", "retention")


def rows():
    return [
        {"name": f'row {i:04d} # <é & "字">', "check": "file_contains",
         "message": 'line\t1\nline 2 <é & "字">', "outcome": STATES[i % len(STATES)],
         "passed": i % 4 == 0, "skipped": i % 4 == 2,
         "details": {"key <&": "value & <", "difference": [1, True], "diff": "a > b\n" * 16}}
        for i in range(ROWS)
    ]


def prepare(root, source):
    shutil.copytree(source / "src", root / "src")
    for name in ("main.kujo", "kennel.toml"):
        shutil.copy(source / name, root / name)
    (root / "render.kujo").write_text(
        "from src.report import " + ", ".join(f"generate_{fmt}_report" for fmt in FORMATS)
        + '\nresults := parse_json(read_file("rows.json"))\n'
        + "".join(f'if args()[0] == "{fmt}" {{ print(generate_{fmt}_report(results)) }}\n'
                  for fmt in FORMATS))
    (root / "rows.json").write_text(json.dumps(
        {"suite_name": 'Suite <é & "字">', "total": ROWS, "passed": ROWS // 4,
         "failed": ROWS // 4, "skipped": ROWS // 4, "test_results": rows(),
         "gate": {"verdict": "fail"}}, ensure_ascii=False))
    (root / "fixture.txt").write_text("content\n")
    # HTTP cases are explicitly skipped. They still exercise the priority plan without network access.
    types = ("file_exists", "http_status", "file_contains")
    tests = [
        {"name": f"case {i}", "check": types[i % 3],
         "params": {"path": "fixture.txt", "expected": "content"},
         "skip": i % 3 == 1}
        for i in range(MIXED_CASES)
    ]
    (root / "mixed.json").write_text(json.dumps({"name": "mixed", "tests": tests}))
    (root / "small.json").write_text(json.dumps({"name": "retention", "tests": tests[:1]}))
    retry_tests = [
        {"id": f"stable-{i}", "name": f"case {i}", "check": "file_exists",
         "params": {"path": "fixture.txt"}}
        for i in range(ROWS)
    ]
    (root / "retry.json").write_text(json.dumps({"name": "retry", "tests": retry_tests}))
    (root / "retry-out").mkdir()
    (root / "retry-out" / "last_run.json").write_text(json.dumps({"ok": True, "data": {
        "suite_id": "retry", "test_results": [
            {"id": entry["id"], "name": f"prior label {i}",
             "outcome": "failed" if i % 2 == 0 else "passed"}
            for i, entry in enumerate(retry_tests)],
    }}))


def validate_render(fmt, report):
    if fmt == "junit":
        suite = ElementTree.fromstring(report)
        assert suite.attrib["tests"] == str(ROWS)
        assert [suite.attrib[key] for key in ("failures", "errors", "skipped")] == [str(ROWS // 4)] * 3
        assert [case.attrib["name"] for case in suite] == [r["name"] for r in rows()]
        assert suite[1][0].attrib["message"] == rows()[1]["message"]
    elif fmt == "ndjson":
        assert [json.loads(line) for line in report.splitlines() if line] == rows()
    elif fmt == "tap":
        lines = report.splitlines()
        assert lines[0] == f"1..{ROWS}".encode()
        assert sum(line.startswith(b"not ok ") for line in lines) == ROWS // 2
        assert sum(b" # SKIP skipped" in line for line in lines) == ROWS // 4
    elif fmt == "html":
        assert report.count(b'class="status-icon"') == ROWS
        assert report.count(b"<details>") == ROWS // 2
        assert b'row 0000 # &lt;' in report and b'&amp; &quot;' in report
    return sha256(report).hexdigest()


def run(runtime, root, workload):
    if workload in FORMATS:
        start = perf_counter()
        report = subprocess.check_output([runtime, "run", "render.kujo", workload],
                                         cwd=root, timeout=120)
        elapsed = (perf_counter() - start) * 1000
        return elapsed, validate_render(workload, report)
    if workload == "retry_plan":
        elapsed, stdout = invoke(runtime, root, ("run", "retry.json", "--json", "--dry-run",
                                                "--only-failed", "--output-dir", "retry-out"))
        plan = json.loads(stdout)["data"]
        assert plan["planned_cases"] == ROWS and plan["test_count"] == ROWS // 2
        assert plan["test_names"] == [f"case {i}" for i in range(0, ROWS, 2)]
        return elapsed, sha256(stdout).hexdigest()
    output = root / "out"
    if output.exists():
        shutil.rmtree(output)
    args = ["run", "mixed.json" if workload == "mixed" else "small.json",
            "--json", "--output-dir", "out"]
    backups = [f"backup-{i:04d}.bak" for i in range(BACKUPS - 2)] + ["é.bak", "字.bak"]
    if workload == "mixed":
        args.extend(("--parallel-workers", "4"))
    else:
        output.mkdir()
        for name in reversed(backups):
            (output / name).touch()
        (output / "unrelated.txt").touch()
        # Use the directory's actual spelling. Some filesystems normalize Unicode names.
        expected_backups = sorted(path.name for path in output.glob("*.bak"))[-25:]
    elapsed, stdout = invoke(runtime, root, args)
    result = json.loads(stdout)["data"]
    assert result["gate"]["verdict"] == "pass"
    if workload == "retention":
        kept = sorted(path.name for path in output.glob("*.bak"))
        assert kept == expected_backups and (output / "unrelated.txt").exists()
        return elapsed, kept
    planned = [f"case {i}" for priority in (1, 2, 0) for i in range(priority, MIXED_CASES, 3)]
    actual = [(row["name"], row["outcome"]) for row in result["test_results"]]
    assert actual == [(name, "skipped" if int(name.split()[1]) % 3 == 1 else "passed") for name in planned]
    assert result["parallel_mode"] == "mixed-heuristic"
    return elapsed, {"case_order_and_outcomes": sha256(json.dumps(actual).encode()).hexdigest(),
                     "parallel_mode": result["parallel_mode"], "coverage": result["coverage"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kujo", required=True)
    parser.add_argument("--baseline-root", required=True, type=Path)
    parser.add_argument("--candidate-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--samples", type=int, choices=range(1, 11), default=3)
    parser.add_argument("--only", action="append", choices=WORKLOADS)
    args = parser.parse_args()
    found = shutil.which(args.kujo)
    if not found:
        parser.error("Kujo runtime is unavailable")
    runtime = str(Path(found).resolve())
    sources = {"baseline": args.baseline_root, "candidate": args.candidate_root}
    results = {}
    receipt = {"runtime": subprocess.check_output([runtime, "--version"], text=True).strip(),
               "platform": platform.platform(),
               "counts": {"report_rows": ROWS, "mixed_cases": MIXED_CASES, "backups": BACKUPS},
               "sources": {key: {"revision": subprocess.check_output(
                   ["git", "-C", source, "rev-parse", "HEAD"], text=True).strip(),
                   "sha256": source_digest(source)} for key, source in sources.items()},
               "complete": False, "results": results}
    with tempfile.TemporaryDirectory() as tmp:
        roots = {key: Path(tmp) / key for key in sources}
        for key, source in sources.items():
            prepare(roots[key], source)
        for workload in args.only or WORKLOADS:
            timings = {key: [] for key in sources}
            evidence = {}
            for repetition in range(args.samples + 1):
                order = list(sources) if repetition % 2 == 0 else list(reversed(sources))
                for arm in order:
                    try:
                        elapsed, evidence[arm] = run(runtime, roots[arm], workload)
                    except subprocess.CalledProcessError as failure:
                        detail = (failure.stderr or failure.stdout or b"").decode(errors="replace")
                        raise RuntimeError(
                            f"{workload} ({arm}) exited {failure.returncode}: {detail[:1000]}"
                        ) from failure
                    if repetition:
                        timings[arm].append(round(elapsed, 1))
                assert evidence["baseline"] == evidence["candidate"], workload
            results[workload] = {"samples_ms": timings, "median_ms": {
                key: median(values) for key, values in timings.items()}, "evidence": evidence["candidate"]}
            args.output.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n")
    receipt["complete"] = True
    args.output.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
