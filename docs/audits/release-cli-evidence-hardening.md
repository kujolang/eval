# Eval CLI and evidence hardening

Repository `kujolang/eval`, branch `main`. Starting revision `dee17c15f7022775a259bbc1f441a52377a57fba`. Verified code revision `115d55bb02f8a5cd2f283af1ec1a72bc89bccb04`. The audited surfaces were CLI admission, history and cached artifact publication, import and export, watched configuration, comparison, baseline creation, and downstream verdict consumption. Standalone execution uses Kujo and POSIX output leases. Dispatch consumes the portable verdict. The ShipCheck example invokes ShipCheck with the installed Kujo runtime.

## Baseline and historical evidence

The pinned local release workflow passed on the disposable baseline checkout, including 85 independent qualification controls. Ten additional controls reproduced the problems below on the same source. Each control was run against the public CLI in a temporary workspace. The historical capability audit identified comparison, report reuse, polling, and shell export as boundaries to review. The fixes below reflect reproduced behavior of the more recent baseline.

| ID | Priority | Baseline finding | Correction and independent control |
|---|---|---|---|
| E1 | P0 | Misspelled flags and missing filter operands could reach setup and execute an unintended scope. Extra positionals and malformed worker counts were ignored. | Validate argument names, operands and arity before dispatch. Preserve value syntax and the worker alias. See `cli_rejects_ambiguous_flags`. |
| E2 | P0 | A misspelled policy stage in the environment disabled the intended stage overlay without a diagnostic. | Require `local`, `ci` or `release` when a stage is specified. Validate direct core use and allow the CLI to override the environment. See `invalid_policy_environment`. |
| E3 | P1 | An explicitly requested missing or invalid import could create a default suite. | Bound Scout and direct imports, validate cases before publishing and preserve an existing suite after failure. See `explicit_import_errors`. |
| E4 | P1 | Watch ignored an empty update, hid read failures and selected a different path from run for a positional config. | Resolve the same config for admission and polling, report unreadable or invalid changes and retry when readable. See `watch_empty_and_missing` and `watch_resume`. |
| E5 | P0 | Modern comparison trusted aggregate counts and contradictory Boolean projections even when the case rows disagreed. Baseline creation admitted the same records. | Validate case IDs, definition digests, outcome projections, trial ordinals and counts before producing either artifact. Legacy counts remain descriptive, with unknown trial coverage preserved. See `compare_rejects_inconsistent_observations` and `reject_non_run_inputs`. |
| E6 | P0 | An interrupted cohort and a live/replay pair could receive a strict comparison label. Partial identity context was also enough for that label. | Treat cancellation, incomplete cohorts and differing execution provenance as partial. Require subject and context digests for strict eligibility. See `comparable_trial_provenance` and the paired positive control `non_kujo_behavior`. |
| E7 | P0 | Run replaced malformed recorded history with a new array. The history command concealed errors. | Admit existing history under the publication lease before setup, bound history reads and writes, and surface corruption. See `keep_unreadable_history`. |
| E8 | P0 | Cached reporting could silently accept new selection and policy flags or a different explicitly selected suite. | Match explicitly selected suite bytes against the saved definition digest, require `--rerun` for execution settings when a cache exists and honor `--dry-run` as a plan. See `cached_report_selection`. |
| E9 | P1 | The standalone diff command used text reads and character counts. Completion silently chose Fish for an invalid shell. | Compare bounded binary digests and show byte counts. Require a supported shell. See `byte_diff_and_completion`. |
| E10 | P0 | Export emitted incidental commands from non-command checks and included skipped commands. Multi-line names could become shell script statements. | Reuse Eval's command check detection, skip disabled cases and collapse metadata to one comment line. See `export_command_selection`. |

## Compatibility and trust boundaries

The receipt and run schemas, CLI command names, config fields, environment variable names, runtime pin and dependencies remain compatible. Stage validation and explicit cached selection are stricter. The migration guide documents corrected usage and recovery for unreadable history. Older aggregate-only files still produce descriptive comparisons. The CLI retains caller-selected paths and existing execution permissions. The artifact-reading paths in this change are bounded. `diff` uses SHA-256 and byte size. A shell export contains trusted suite commands and has no Eval execution checks or isolation boundary. For full gate semantics, execute the suite through Eval. Matching run metadata describes comparability. Use independent receipt verification for content integrity and a trusted provenance chain for producer identity.

The existing cross-repository runtime import issue remains documented in the [prior thoroughness audit](release-thoroughness-hardening.md). The ShipCheck control passed with `--isolated-imports` and the pinned runtime on PATH. Eval and Dispatch needed no cross-repository source edits.

## Performance and efficiency

The paired CLI benchmark ran three measured pairs after warm-up on each runtime and verified identical canonical observations and report bytes after excluding measured duration.

| 1,000-case command | Kujo 1.8.1 median before → after | Kujo 1.10.0 median before → after |
|---|---:|---:|
| Run and publish with checksums | 1,575.2 → 1,627.2 ms | 841.5 → 807.2 ms |
| Cached report | 1,133.7 → 1,164.8 ms | 424.8 → 442.2 ms |
| Case comparison | 954.4 → 1,006.5 ms | 374.6 → 462.9 ms |
| Receipt verification | 422.2 → 414.3 ms | 387.0 → 391.3 ms |

The first per-case digest validator took 1,712.7 ms on the pinned runtime. Batching the alphabet check brought it to 1,006.5 ms while retaining each case’s fixed-width check. The qualification controls reject wrong-width, non-hex, non-ASCII, and newline-containing digests. See the receipt for full samples and output parity.

The measured fixture uses distinct checks on a shared file. It does not measure other suite shapes, peak memory, model inference, package installation or release network activity.

## Checklist and verification

| Phases | Evidence |
|---|---|
| 0–2 | Read the historical capability and gap reports. Reviewed admission, dispatch, reporting, history, receipt, comparisons and downstream controls. Ran the baseline release workflow and reproduced ten issues. |
| 3–6 | Used bounded native input paths. Compared CLI elapsed time and independently checked retained results. Preserved structured failure output and reduced accidental work from invalid requests. |
| 7–9 | Examined accepted flags, stage fallback, shell export, evidence validation, watch recovery, and publication. Verified available lifecycle, typed result and concurrency controls. |
| 10–16 | Reviewed runtime pin, command and documentation parity, package exports, generated artifacts, historical admission and consumer compatibility. Hosted deployment and performance under other runtimes and machines remain separate. |
| 17–18 | Committed tested fixes and expanded independent controls and mutation coverage. |

- `KUJO_BIN=<1.8.1> KUJO_EVAL_CHANGELOG_BASE_REF=dee17c1 bash scripts/release_quality_gates.sh` executed the local release workflow. Baseline and candidate passed with the default local human-signoff setting.
- `python3 tests/qualification/qualify.py --kujo <runtime>` passed 95 of 95 independent controls on both Kujo 1.8.1 and 1.10.0.
- `python3 tests/qualification/mutations.py --kujo <1.8.1> --output <receipt>` detected all 8 intentional regressions in disposable source copies.
- `KUJO_BIN=<1.8.1> <1.8.1> test-run tests/<suite>_tests.kujo -v` passed 399 tests across 9 suites on the pre-batching revision. Both snapshot storage runtimes and the artifact contract passed. Both independent suites and the release workflow also ran after batching.
- `python3 tests/qualification/corpus.py ~/kujo-eval-retrospective --kujo <1.10.0> --output <receipt>` matched and admitted 901 of 920 archived definitions with zero admission changes. 19 definitions lacked matching bytes. Historical evaluation commands executed: 0.
- `python3 tests/qualification/dispatch.py ../dispatch --kujo <1.8.1> --output <receipt>` verified four Dispatch projections. One ShipCheck integration case passed from the ShipCheck checkout using the pinned runtime with isolated imports.
- `git diff --check` passed. Hosted release workflows, the optional human signoff, and publication were outside this verification.

[Machine-readable qualification and benchmark receipt](../qualification/release-cli-evidence-hardening.json).
