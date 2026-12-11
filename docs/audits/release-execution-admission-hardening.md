# Eval execution admission and prefetch hardening

Repository `kujolang/eval`, branch `main`. Starting revision `34e138377c9c0387a1fc163e132ab7e35bbfe2b6`. Verified product source `268e8ff56600c7872fda8d96a40ff5e7ba954d3f`. This pass reviewed policy layered from profiles and stage overrides, execution admission, prerequisite scheduling, case lifecycle, command and file assertions, mixed workloads, and watch polling. The runtime remains the pinned Kujo release binary. Dispatch consumes the workflow projection, and ShipCheck remains a downstream gate consumer.

## Baseline and findings

The pinned local release workflow passed on the baseline. Twelve new independent controls demonstrated incorrect behavior on that revision. A thirteenth verified that the previous cancellation contract still stops repeated trials after a cancelled teardown. All scenarios used disposable offline fixtures.

| ID | Priority | Baseline finding | Implementation and control |
|---|---|---|---|
| X01 | P0 | A one-field stage overlay cleared inherited command restrictions, allowlists and other policy settings through implicit defaults. | Preserve sparse overlays and apply defaults only where defined. Preview and execution agree on overrides. `partial_stage_inherits_settings`. |
| X02 | P0 | Unknown stage names and malformed policy fields could pass admission and silently change policy. | Validate stage and field names, types and enumerated values. Align the schema and lint. `malformed_policy_overlays`. |
| X03 | P0 | Malformed retry and timeout values fell back silently. Huge second counts could overflow when converted to milliseconds. | Reject out-of-range values at admission. Preserve numeric strings previously accepted by the CLI. `invalid_execution_budgets`. |
| X04 | P1 | Dry-run plans said selected cases would execute even when prerequisites were excluded. | Report only eligible cases in the execution list and retain blocked case names separately. `dry_plan_blocks_unavailable_dependencies`. |
| X05 | P0 | A case with a passing assertion and failed cleanup satisfied dependencies and let a stop-on-failure suite continue. | Preserve assertion evidence, block dependents and respect the stop policy after cleanup errors. `cleanup_controls_dependencies_and_stop`. |
| X06 | P0 | File and stdout JSON shape assertions treated malformed required-key lists as valid or empty. | Validate shapes before reading or spawning the command. Index required keys to remove repeated linear scans. `json_shape_rejects_invalid_key_spec`. |
| X07 | P0 | Unset environment variables could satisfy an empty-string expectation. Whitespace in expected values was discarded. | Require explicit string expectations, preserve exact bytes and distinguish unset from empty. `environment_values_are_exact`. |
| X08 | P0 | Invalid expected process exit statuses silently became zero. | Reject malformed exit-status expectations before launching the producer. `reject_malformed_exit_status`. |
| X09 | P0 | A literal snapshot update could run after prefetch had already cached its old contents. | Keep snapshot-writing suites in author order and read dependent bytes after the write. `snapshot_update_preserves_read_order`. |
| X10 | P1 | Mixed prefetch read cases excluded by selection and counted Unicode characters as bytes. | Admit selected cases, leave allowlisted paths to the normal checked reader, and report byte lengths of captured observations. `mixed_prefetch_respects_selection`. |
| X11 | P1 | Parallel cache admission multiplied the per-file read cap by the number of files. | Admit at most 32 MiB of observed file sizes in both fast and mixed paths. Evaluate excess inputs through ordinary reads. `prefetch_budget_falls_back_to_reads`. |
| X12 | P1 | Non-integer watch settings silently selected defaults or clamped values. | Reject invalid bounds before reading the config or entering the watch loop. `watch_rejects_invalid_bounds`. |

## Compatibility and trust boundaries

The runtime pin and result schema versions remain available. Valid suites keep their output contracts. A dry-run plan adds `blocked_test_names` when relevant. Existing numeric-string retry and timeout inputs are still accepted when they contain valid in-range integers. Command and file checks keep the runner's host permissions. Prefetch budgeting uses the observed file sizes in the stable workspace assumed by Eval. It bounds admission rather than measuring peak resident memory. Policy overlays inherit omitted values and replace explicitly supplied lists.

This pass required no changes to other Kujo repositories. The previously documented module-resolution issue still calls for `--isolated-imports` when testing Eval from another Kujo checkout. The ShipCheck contract case used that option and the pinned runtime on PATH.

## Performance and efficiency

With 1,200 required keys and 200 extra keys, the direct JSON shape check on Kujo 1.10.0 went from 5,001.5 ms to 80.7 ms. Python independently confirmed every required key and extra key, and the returned observations had the same digest.

| 1,000-case command | Kujo 1.8.1 median before → after | Kujo 1.10.0 median before → after |
|---|---:|---:|
| Lint | 403.2 → 399.1 ms | 327.7 → 326.1 ms |
| Dry run | 518.0 → 510.1 ms | 332.7 → 317.3 ms |
| Checksummed execution | 1,489.9 → 1,507.6 ms | 738.4 → 740.2 ms |
| Cached report | 1,304.7 → 1,304.7 ms | 389.9 → 394.6 ms |
| Case comparison | 998.5 → 973.7 ms | 379.4 → 376.4 ms |

Both benchmark procedures used a warm-up pair and three measured pairs with alternating order. Reproduce using `python3 tests/qualification/json_shape_benchmark.py --kujo <runtime> --baseline-root <baseline> --candidate-root <candidate> --output <receipt>` and the same options with `tests/qualification/cli_latency_benchmark.py`. Full samples and matched evidence digests are in the receipt.

The resource fixture checked five 7 MiB files in each cache mode. Four files were prefetched and all five assertions completed. The 32 MiB admission bound applies to optimization only. The benchmark measures process elapsed time for the specified workloads. Memory peaks, model activity, package installation and network calls were outside the benchmark.

## Checklist and verification

| Phases | Evidence |
|---|---|
| 0–2 | Read package, schema, execution and prior audits. Established the pinned release baseline and reproduced each changed behavior with separate controls. |
| 3–6 | Compared the 1,000-case CLI and large JSON checks. Reviewed plan output, cache accounting, selection and retained evidence. |
| 7–9 | Reviewed policy admission, process statuses, prerequisite failures, teardown cancellation, polling, and concurrent file observations. Kept existing output leases and publication rules. |
| 10–16 | Updated configuration documentation and validation, checked artifact and downstream contracts, and re-admitted archived definitions. Runtime and package dependency pins stayed fixed. |
| 17–18 | Implemented scoped fixes, added regression controls and mutation checks, and qualified the resulting source. |

- `KUJO_BIN=<1.8.1> KUJO_EVAL_CHANGELOG_BASE_REF=34e1383 bash scripts/release_quality_gates.sh` passed on the candidate. Default local human signoff was skipped.
- `python3 tests/qualification/qualify.py --kujo <runtime>` passed 118 of 118 independent controls on Kujo 1.8.1 and 1.10.0.
- `python3 tests/qualification/mutations.py --kujo <1.8.1> --output <receipt>` detected all 13 intentional regressions.
- `KUJO_BIN=<1.8.1> <1.8.1> test-run tests/<suite>_tests.kujo -v` passed 399 tests across nine suites. The CLI suite initially expected the old risk score from the dropped restrictions. A test-only correction at `5734694` asserted the inherited restrictions and passed all 41 CLI tests. Both snapshot storage modes and the artifact contract passed.
- `python3 tests/qualification/corpus.py ~/kujo-eval-retrospective --kujo <1.10.0> --output <receipt>` admitted 901 of 920 archived definitions with no admission changes. 19 entries lacked matching bytes. Historical executions: 0.
- `python3 tests/qualification/dispatch.py ../dispatch --kujo <1.8.1> --output <receipt>` verified four independent portable verdict projections. One isolated ShipCheck release-gate case passed.
- `git diff --check` passed. Hosted CI and official release approval are separate.

[Machine-readable qualification and benchmark receipt](../qualification/release-execution-admission-hardening.json).
