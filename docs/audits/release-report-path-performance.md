# Eval report and planning performance

This pass audited `kujolang/eval` on `main` from `b2b3dca7bbe617fecad87a8f4a08744f73175629` through verified implementation and qualification source `5e6476a`. Eval executes deterministic evaluation suites and publishes evidence for standalone users and downstream consumers. The release pin remains Kujo 1.8.1. The [previous CLI latency pass](release-cli-latency-hardening.md) covered the ordinary all-pass Markdown path. This pass covers secondary renderers, selection, scheduling, and retained files.

## Findings

| ID | Priority | Area | Source evidence | Change and verification | Status |
|---|---|---|---|---|---|
| P1-1 | P1 | Backup retention | `main.kujo` compared every pair of backup names before pruning. | Call the pinned runtime's native lexical sort. The benchmark independently verifies the 25 retained names, including non-ASCII names, and an unrelated file. | Fixed |
| P1-2 | P1 | HTML rendering | `src/report.kujo` escaped one character per iteration and appended every field to the full accumulated document. | Escape with four ordered native replacements. Render each case in a local buffer and join the completed case strings once. Confirm direct escape behavior and exact renderer parity. | Fixed |
| P1-3 | P1 | JUnit and TAP | Both formats classified the full population twice and appended to a growing string. JUnit escaped messages even when it emitted no message. | Classify and render together. Keep the acceptance-gate row and skip/error distinctions. Verify XML with an independent parser and check exact TAP bytes. | Fixed |
| P1-4 | P1 | Retry planning | `--only-failed` checked the selected names linearly for each case. Reading prior results entered legacy outcome inference even when rows already had canonical outcomes. | Batch saved-result projection in the outcome module and index selected names once. Keep the existing array in persisted selection evidence. Keep stable ID lookup and legacy fallback. Verify the selected order and renamed case labels. | Fixed |
| P1-5 | P1 | Mixed planning | `src/eval_core.kujo` repeatedly projected and normalized case names to see whether stable priority buckets had reordered admitted cases. | Detect a priority decrease while building stable buckets. Keep the original sequence when sorting is unnecessary or a dependency or retry prevents it. | Fixed |
| P2-1 | P2 | NDJSON | The renderer reallocated the whole output on every row. | Fill an ordered line array and join once. Independently parse every line and match output bytes. | Fixed |

## Baseline and method

The previous qualification report records the full baseline test gate at `b2b3dca`. The new baseline controls recheck HTML escaping and the mixed scheduler before comparing changes. The initial diagnostic exercised 260 existing backup names on Kujo 1.8.1 and identified the standalone quadratic cost. The final matched comparison uses 120 backups so repeated sampling stays practical.

The benchmark performs a warm-up pair followed by two timed pairs on Kujo 1.8.1 and three on Kujo 1.10.0, alternating the order of baseline and candidate. All timings capture fresh process startup. The four renderer probes load the same 800 mixed-outcome result rows and compare exact bytes. Mixed planning and execution exercise 401 cases and prefetch. HTTP cases are explicitly skipped, with no network requests. Retry planning reads an existing legacy result for 800 renamed cases and selects the 400 with prior failures. Retention publishes one case with 120 pre-existing backups and validates the exact survivors. The main matrix uses `f928a8b`. A three-pair targeted rerun at `5e6476a` replaces the retry-plan row after the final saved-result projection change.

```sh
python3 tests/qualification/report_path_benchmark.py \
  --kujo /path/to/kujo \
  --baseline-root /path/to/b2b3dca \
  --candidate-root /path/to/f928a8b \
  --output /path/to/report-path-timings.json
```

Use `--samples 2` for the pinned-runtime matrix. For the final retry measurements, use `--candidate-root /path/to/5e6476a --only retry_plan` and the default three timed pairs.

## Performance

| Workload | Kujo 1.8.1 baseline → candidate | Kujo 1.10.0 baseline → candidate |
|---|---:|---:|
| HTML render | 6,314.6 → 727.6 ms | 3,040.8 → 388.5 ms |
| JUnit render | 3,053.3 → 329.1 ms | 549.1 → 200.8 ms |
| TAP render | 2,601.9 → 310.5 ms | 411.2 → 157.5 ms |
| NDJSON render | 237.9 → 106.4 ms | 209.1 → 73.7 ms |
| Mixed CLI run | 7,769.4 → 5,609.0 ms | 1,166.7 → 951.1 ms |
| Failed-case dry run | 6,118.5 → 538.0 ms | 656.7 → 343.0 ms |
| Run with backup pruning | 10,834.8 → 1,003.0 ms | 283.2 → 210.1 ms |

Timings are local medians. Renderer probes and CLI runs are different measurement boundaries. The receipt retains individual samples, source digests, and comparison evidence. The mixed CLI workload includes real file evaluation and is still the longest measured candidate path on the pinned runtime.

An earlier retry implementation reduced plan selection time but left saved-run processing at roughly 5.7 seconds in the CLI on Kujo 1.8.1. A stage probe measured 69 ms after moving the scan and projection into the outcome module. The final paired retry timing includes startup, suite admission, saved-result loading, and dry-run planning.

The initial system-volume attempt hit a disk-space error, so final measurements and qualification used an isolated HFS+ RAM scratch volume. The retention probe uses filenames as reported by the filesystem to account for Unicode normalization. Concurrent desktop load varied during sampling, so the measurements establish behavior on these fixtures and this host.

## Compatibility and boundaries

The renderer tests compare exact HTML, JUnit, TAP, and NDJSON bytes, including Unicode and mixed outcomes. Report caching keeps its renderer version because the output format and bytes match. The run verdict, receipt, policy, selection schema, stable case IDs, and backup retention order keep their existing contracts. All changes are internal to Eval and introduce no dependencies, environment variables, or new command flags.

Inputs, output checking, and process boundaries were reviewed where the performance changes touch them. Escaping, retry suite binding, publication leases, and filesystem deletion rules keep their existing checks. This pass applied no security changes. Agent-facing command output and documentation keep their current summary and full-evidence paths. The full renderer results are intentionally retained.

## Checklist coverage and remaining work

| Phases | Evidence |
|---|---|
| 0–4 | Reviewed config admission, module and CLI entry points, backend report formats, mixed scheduling, selection, and publication. Measured wall time and exact output parity. Peak memory, install size, and build speed were outside the measured workload. |
| 5–9 | Kept full case and error output, report escaping, output order, and publication safety. Reviewed retry selection and legacy input handling. Token consumption was outside the scope of these offline fixtures. |
| 10–16 | Kept runtime, CLI, evidence, and schema contracts. Reviewed smoke coverage, fixture budgets, release gates, and agent-facing docs. No host-dependent latency threshold was added. |
| 17–18 | Applied the measured fixes and reran paired benchmarks, independent qualification, and native and release checks. |

Needs more evidence on suites dominated by external runtimes or live services, and on workloads above the measured result sizes. Build and package changes and cross-repository code changes were outside this performance pass.

## Verification

- `KUJO_BIN=<1.8.1> KUJO_EVAL_CHANGELOG_BASE_REF=b2b3dca bash scripts/release_quality_gates.sh` passed the local release workflow and 10 fixture outputs. It included 79 independent controls. The workflow used its default human signoff setting.
- `python3 tests/qualification/qualify.py --kujo <1.10.0>` passed 79 controls. Targeted baseline qualification passed the two added controls.
- `KUJO_BIN=<1.8.1> <1.8.1> test-run tests/<suite>_tests.kujo -v` passed 399 assertions over 9 suites.
- `<1.8.1> run tests/snapshot_storage_tests.kujo` and `<1.8.1> run --interpreter tests/snapshot_storage_tests.kujo` passed.
- `KUJO_BIN=<1.8.1> bash scripts/verify_artifact_contract.sh` and `git diff --check` passed.

[Machine-readable benchmark and verification receipt](../qualification/release-report-path-performance.json).
