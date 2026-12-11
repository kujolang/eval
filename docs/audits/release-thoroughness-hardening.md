# Eval evidence thoroughness hardening

Repository `kujolang/eval`, branch `main`. Baseline `029fcb6`. Verified source `b005f00`. This pass examines how Eval forms verdicts from directory and JSON observations and how receipt verification reconciles its retained evidence.

## Findings

| ID | Priority | Observed baseline behavior | Correction | Independent control |
|---|---|---|---|---|
| T1 | P0 | `directory_diff` swallowed entry read failures and reported identical directory names as equal despite different nested binary contents. | Walk bounded trees, retain entry type and regular-file digests, and return an evaluator error for incomplete evidence. | `directory_tree_evidence` |
| T2 | P1 | `directory_contains` counted a directory as a file and normalized malformed thresholds to its default. | Count immediate regular files and reject invalid thresholds. | `directory_file_count` |
| T3 | P0 | A fractional JSON number satisfied `expected_type: int`. Unknown type names bypassed runtime type checking. | Distinguish integer, float, and number and fail invalid type definitions before evaluation. | `json_numeric_type_evidence` |
| T4 | P0 | JSON equality conflated text with boolean values, inferred an empty expectation from an omitted field, and tolerated missing path separators. | Compare JSON values directly, require explicit expectations, validate path syntax, and share definition checks with lint. | `json_oracle_definition_evidence` |
| T5 | P0 | An unpinned receipt could verify a failed cohort whose trial records disagreed with its flattened rows, summary, or verdict. | Reconcile projections, trial identity and context, recorded counts, wall time, evidence status, and the cohort verdict. | `receipt_cohort_consistency` |
| T6 | P0 | A passing case could still verify after its final passing attempt was removed. | Check case digests, ordered attempts, retry recovery, final observations, and receipt resource fields. | `receipt_attempt_consistency` |

All six independent controls reproduced an incorrect baseline result. Positive controls retained valid directory equality, a correctly typed JSON value, valid failed and passing receipts, and valid strict repeated runs. The mutation harness additionally verifies that the new controls detect weakened JSON, directory, and receipt rules.

## Compatibility

Existing commands, exit classes, environment variables, runtime pin, and artifact versions remain available. The directory and JSON reference documents describe corrected behavior and bounds. The verifier now rejects internally inconsistent v1 receipts. The historic results and exact definition bytes remain untouched. Suite admission remains distinct from lint and from observing a candidate. Authorship and completeness relative to an independent suite definition remain outside unpinned receipt verification.

The directory bound is 10,000 observed entries and 256 MiB of regular-file data per tree. The walk uses bounded native operations, sorted evidence paths, and the established stable-workspace assumption. The release path passes a separate workflow-control projection to Dispatch. ShipCheck’s checked-in example supplies an explicit integer expectation matching its numeric gate field. No downstream code changes were necessary.

## Cross-repository follow-up

A bare Eval invocation from ShipCheck's checkout selected ShipCheck's `src.report` and exited 4 before suite admission on baseline and candidate, on both installed runtimes. `KUJO_MODULE_PATH` alone also failed on Kujo 1.10.0. Passing `--isolated-imports` resolved Eval's module on both runtimes. The documented invocation passed the selected ShipCheck gate assertion. The Kujo Agent Project launcher currently supplies the environment variable without the isolation flag in the inspected source. Launcher qualification belongs in `kujolang/kujo`. SignalBox capture `cap_365e6e67-208b-4b34-9ffb-5c63dad32c80` and signal `sig_7d19788f-7e8c-40c2-a697-d8b25cc6afe9` preserve the evidence and the open review.

## Receipt scale

The 1,000-case receipt check matched canonical evidence across baseline and candidate. On the pinned runtime, median process wall time went from 567.0 ms to 792.4 ms. Median child CPU time went from 521.2 ms to 708.4 ms. This is the cost of deeper verification on the measured host and fixture. The benchmark measured three alternating pairs after warm-up using the existing CLI scale fixture.

## Checklist coverage

| Phases | Evidence |
|---|---|
| 0–2 | Reviewed run admission, assertion dispatch, receipt construction and verification, and canonical schema and consumer contracts. Recorded baseline release gate before product edits. |
| 3–4 | Reused bounded binary hashing and directory listing. Recorded receipt verification timings on the existing scale fixture. Package and build efficiency were outside this thoroughness pass. |
| 5–6 | Kept the agent-facing CLI, full-case evidence, and portable projection. Used concise machine-readable verification results. Token use was unmeasured in offline controls. |
| 7–9 | Tested unreadable-evidence classification, malformed JSON assertions before command execution, digest-bound receipts, repeated cohorts, and publication/concurrency controls. The patch does not alter leases or command permissions. |
| 10–16 | Reviewed runtime pin, schema descriptions, examples, consumer shape, and regression gates. Expanded independent controls and mutation coverage. External services and packaged distribution were outside local verification. |
| 17–18 | Applied scoped fixes and verified the same source on the pinned and current installed runtimes. |

## Verification

- Baseline and candidate passed `KUJO_BIN=<1.8.1> bash scripts/release_quality_gates.sh`. Both commands used disposable checkouts and the candidate used the baseline changelog ref. Local default human signoff was skipped.
- `python3 tests/qualification/qualify.py --kujo <runtime>` passed 85 independent controls on Kujo 1.8.1 and 1.10.0. The six new regression controls failed on the old source as expected.
- `python3 tests/qualification/mutations.py --kujo <1.8.1> --output <receipt>` detected six of six deliberate mutations in disposable source copies.
- With `KUJO_BIN=<1.8.1>`, nine `kujo test-run tests/<suite>_tests.kujo -v` suites passed 399 assertions. Both snapshot storage modes and `bash scripts/verify_artifact_contract.sh` passed.
- `python3 tests/qualification/dispatch.py <dispatch> --kujo <1.8.1> --output <receipt>` verified four portable control projections. `kujo run --isolated-imports <Eval>/main.kujo run tests/shipcheck_eval.json --filter 'gate JSON' --json --output-dir proof` independently passed the selected ShipCheck case from the ShipCheck checkout.
- `python3 tests/qualification/corpus.py ~/kujo-eval-retrospective --kujo <1.10.0> --output <receipt>` compared admission for 901 hash-matched archived definitions out of 920, with 0 admission changes. Historical checks executed: 0.
- `bash scripts/verify_docs_command_parity.sh`, `bash scripts/verify_readme_counts.sh`, and `git diff --check` passed.

[Machine-readable qualification receipt](../qualification/release-thoroughness-hardening.json).
