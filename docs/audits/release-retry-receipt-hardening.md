# Eval retry selection and receipt hardening

## Repository and baseline

Repository `kujolang/eval`, branch `main`. Starting revision `2031c8685a49151f809067542ae930fc1ede8c11`. Verified implementation `36836ac954fe49f4dfc993d644a7b07b9fba44a7`. Eval executes deterministic checks and publishes evidence for operators and downstream orchestration. The runtime pin stayed fixed. The pinned baseline passed all release gates with 119 independent controls. Six new controls reproduced incorrect baseline behavior.

## Findings

| ID | Priority | Baseline behavior | Implemented correction and independent control |
|---|---|---|---|
| RR-01 | P0 | Failed-case reruns skipped previously passing prerequisites, so a repaired dependent could never execute. | Expand the retry selection in reverse dependency order. Respect explicit filters and skips. Record the original failures and added prerequisites separately. `retry_selects_transitive_prerequisites`. |
| RR-02 | P2 | Repeated trials duplicated names in the flat failure list. | Emit unique names in first-observation order. Preserve every case and trial observation. `cohort_failed_names_are_unique`. |
| RR-03 | P0 | Comma-only tag filters normalized to empty and enabled the entire suite. | Reject explicit selectors with no tags before hooks. Keep valid comma-separated selection. `empty_tag_list_is_not_all_cases`. |
| RR-04 | P0 | Receipt verification accepted malformed outcome policies and requirement metadata. | Share admission policy validation with receipt verification. Check case requirement/group types and validate case-definition digest widths and alphabet. `receipt_rejects_invalid_policy_and_case_types`. |
| RR-05 | P0 | Lifecycle operations with unknown phases or contradictory exit statuses could verify. Cancellation and execution error totals could disagree with observations. | Validate lifecycle records and reconcile run cancellation and execution error counts. `receipt_reconciles_lifecycle_and_execution`. |
| RR-06 | P0 | Trial-local counts and cancellation could disagree with their recorded results while the outer receipt verified. | Recompute each matching trial's errors, cancellation and counts. Account for rejected trials when verifying the cohort total. `receipt_reconciles_trial_execution_counters`. |

## Compatibility and security

Suite configuration and receipt schema versions, dependency pins and existing commands remain available. `--only-failed` may now execute prerequisites. Explicit filters and configured skips still constrain it. `last_failures.json` remains an array of names. The verifier rejects inconsistent receipts of the existing format. The digest check batches the character validation after checking each width. Verification establishes consistency and byte integrity. Authenticity requires an independently trusted digest or source.

Run and report still publish the original case and trial evidence. Retry closure visits the dependency plan once in reverse and preserves the existing execution order. Adjacent source repositories stayed untouched. Dispatch accepted all four verdict projections. The isolated ShipCheck case passed with the pinned runtime on PATH. The existing cross-repository module-shadowing constraint and its `--isolated-imports` workaround remain documented in the prior thoroughness audit.

## Performance

The existing CLI benchmark alternated baseline and candidate launches for three measured pairs after warm-up. Its 1,000-case fixture uses independent file-existence checks and verifies the output and artifact digests. Receipt verification gained validation work. Wall times below cover complete process launches on the measured host. Peak memory, package size and model use were outside this measurement.

| 1,000-case command | Kujo 1.8.1 median before → after | Kujo 1.10.0 median before → after |
|---|---:|---:|
| Checksummed run | 1,978.0 → 1,944.4 ms | 1,150.8 → 1,184.9 ms |
| Cached report | 1,530.3 → 1,631.2 ms | 529.7 → 550.5 ms |
| Case comparison | 1,050.7 → 1,092.4 ms | 559.3 → 571.9 ms |
| Receipt verification | 453.9 → 483.9 ms | 461.3 → 478.1 ms |

## Checklist and verification

| Phases | Evidence |
|---|---|
| 0–2 | Reviewed CLI, admission, public artifacts and static contracts. Isolated the baseline and reproduced six findings before editing. |
| 3–6 | Checked retry amplification, preserved full case evidence, bounded digest inputs and measured the existing CLI scale workload. |
| 7–9 | Checked malformed selectors, cleanup and cancellation reporting, receipt consistency and existing publish controls. |
| 10–16 | Kept runtime and package pins, qualified old suite definitions and checked CLI, artifact and consumer compatibility. Model-dependent paths and package distribution remain outside local qualification. |
| 17–18 | Added independent controls for all six findings and mutation checks for retry and receipt logic. Ran local release and native gates. |

- `KUJO_BIN=<1.8.1> KUJO_EVAL_CHANGELOG_BASE_REF=2031c86 bash scripts/release_quality_gates.sh` passed. Default local human signoff was skipped.
- `python3 tests/qualification/qualify.py --kujo <runtime>` passed 125 of 125 controls on both Kujo 1.8.1 and 1.10.0.
- `python3 tests/qualification/mutations.py --kujo <1.8.1> --output <receipt>` detected all 15 mutations.
- `KUJO_BIN=<1.8.1> <1.8.1> test-run tests/<suite>_tests.kujo -v` passed 403 tests across nine suites. Both snapshot storage modes and the artifact contract passed.
- `python3 tests/qualification/corpus.py ~/kujo-eval-retrospective --kujo <1.10.0> --output <receipt>` found 901 of 920 hash-matched definitions with zero admission changes. Historical commands executed: 0.
- `python3 tests/qualification/dispatch.py ../dispatch --kujo <1.8.1> --output <receipt>` passed. ShipCheck's selected gate control passed independently.
- `python3 tests/qualification/cli_latency_benchmark.py --kujo <runtime> --baseline-root <baseline> --candidate-root <candidate> --samples 3 --output <receipt>` matched canonical case evidence on both runtimes.
- `git diff --check` passed. Hosted CI and official release approval are separate.

[Machine-readable qualification and benchmark receipt](../qualification/release-retry-receipt-hardening.json).
