# Eval outcome and assurance reference

Eval verifies observable claims about software, workflows, AI outputs and artifacts. A case defines an oracle and a condition. The run reports what the oracle observed, how much of the evaluation executed, and whether the configured gate passed. A product release remains a decision for the consuming workflow.

## Run and case records

| Field | Meaning |
|---|---|
| `outcome` | Exclusive case state. Possible states are `passed`, `failed`, `skipped`, `not_executed`, `blocked`, `invalid_input`, `evaluator_error`, `timed_out`, `cancelled` and `inconclusive`. |
| `passed`, `skipped` | Compatibility projections. Exactly one matching flag can be true. Both are false for a blocked or unvisited case. |
| `requirement`, `requirements`, `groups` | Gate role, external requirement references and locally assigned group names. |
| `attempts`, `recovered_after_retry` | Numbered case attempts, duration, diagnostics and reason for a retry. Only an assertion failure is retried. Hook, semantic input and evaluator faults remain visible. |
| `lifecycle` | Suite setup, case setup, case teardown, suite teardown and evidence preflight/finalization records. A failed setup blocks its checks. Teardown failure leaves any already observed product outcomes intact and blocks acceptance. |
| `coverage`, `outcomes` | Planned and executed assertions, mandatory passes, required groups and mutually exclusive outcomes. |
| `gate` | Policy verdict and reason. Recoverable product retries, infrastructure errors, and coverage have explicit effects on this verdict. |
| `trials`, `trial_summary` | Each repeated trial and its verdict. The top-level rows cover all recorded trials, and cases have a trial index. Cancelled runs stop initiating subsequent trials. |

A normal `file_exists` mismatch is a failed assertion. A missing file that a JSON evaluator needs to open is an evaluator failure. A timeout or absent command is an execution problem. A captured negative native process status indicates cancellation or signal termination, without identifying which signal occurred. A process killed before publication may leave no result. Consumers must treat an absent or unverifiable receipt as incomplete.

`pass_rate` uses passed cases divided by planned cases. `executed_pass_rate` divides passed cases by completed product assertions, which are passed plus failed. `mandatory_pass_percent` divides passed mandatory cases by planned mandatory cases. Percentages are integer percentages rounded down. Zero denominators are unknown and represented by JSON null or `n/a`. Historical aggregates with unknown outcome classes cannot establish present coverage.

For `run` and its summary channel:

| Exit | Gate | Meaning |
|---|---|---|
| 0 | `pass` | Completed the configured gate. Check `gate.mode` before treating it as a strict result. |
| 1 | `fail` | A gating assertion failed. Its outcome does not imply that the whole suite executed. |
| 2 | `inconclusive` or input error | Coverage failed, execution or evidence was faulty, or publication did not complete. |

`report` returns success when it renders a result, including a failed evaluation. Read the persisted gate and `exit_code` fields for the evaluation verdict. A report that executes a suite, through `--rerun` or when no saved run exists, publishes the same run evidence as `run`. For strict reruns, select a fresh output directory. When a saved run exists but cannot be read or disagrees with its receipt, use an explicit rerun. The v1 portable result maps `inconclusive` to `indeterminate` with `evaluation_status` set to `error` or `blocked`. Informational failed assertions are warnings in that projection.

A cached report checks that a present receipt binds the saved run, including the run and suite identities, gate, and coverage. If the manifest already has checksums, the report keeps checksums enabled and verifies retained run data, history, the portable result, and any declared receipt before rendering. Cached rendering checks the portable verdict and its counts against the saved run and refreshes the evidence references to the new report and summary. It preserves the evaluation result ID, decision, original timestamps, and receipt bytes. If a retained file fails verification, restore it from trusted evidence or run the suite in a fresh output directory. A cached report does not rerun assertions or revalidate the original subject files. Use `verify-receipt` to check subject and evidence files and recompute coverage and summary counts from the saved cases.

`report --history --last N --json` returns the newest retained entries in their original order and includes `total_entries` before limiting. Without `--last`, it returns the full retained history. Text output shows the recorded gate verdict alongside the counts. Legacy entries without a recorded verdict display `verdict unavailable`.

If the directory has a checksummed manifest, history inspection and live runs verify the retained history bytes against it. Runs in that directory keep checksums enabled. A missing or changed history covered by the manifest is rejected before suite hooks execute. Restore the original bytes from trusted evidence or use a fresh output directory to start new history.

Fresh and cached machine summaries carry the same verdict, outcomes, trial counts, and rates. The compact terminal summary shows the planned and executed assertion rates. The executed rate is `n/a` when no assertions completed.

JUnit and TAP include a synthetic acceptance gate error when the suite failed
without a corresponding failed case in the visible rows. Incremental Markdown
reports track rendered totals, timestamps, and parallel status. The report API
accepts a single filename within its output directory.

For completed `run` and `report` commands, JUnit, TAP, and NDJSON go to standard output without progress lines or a save notice. Redirect that output or read the matching artifact. `--json` takes precedence and emits the CLI result envelope. For `run`, `--summary-only` prints the compact summary in place of the selected report. NDJSON contains one record per case. Read `summary.json` or `cli-summary.json` for the gate and coverage. An unsupported or missing `--format` value exits 2 before executing a suite.

JUnit and TAP emit a synthetic case error when a saved aggregate declares a different number of cases than the number of retained case rows. TAP uses the emitted row count in its plan, and only Eval emits skip directives. A successfully rendered report can still contain failed or incomplete checks. The saved historical record is preserved.

Case dependencies use case names. Eval plans prerequisites before dependents, including forward references. Unknown dependencies or cycles are execution errors detected before suite hooks. A text `--seed` makes scheduling reproducible and respects prerequisite ordering. Filters still apply to prerequisites. A dependent is blocked when any prerequisite does not pass in the current trial.

`--only-failed` reads the prior saved result for the selected suite and verifies its result digest when a receipt is present. It matches current cases by stable ID and includes prerequisite cases in dependency order. Explicit filters and skips still apply. The saved selection lists added prerequisites in `retry_prerequisite_names`. Legacy results can match by suite and case name. If no readable saved result is available, run the suite first. The separate `last_failures.json` file lists each failed case name once. The saved run retains every observation and attempt. Watch mode continues after completed failed or inconclusive runs. At its polling limit, it returns the outcome of the latest attempted evaluation, or 0 if it observed no change.

## Policies

`acceptance.mode: standard` is the default for a standalone smoke or exploratory run. At least one assertion must complete. Evaluation errors block acceptance. A failed mandatory or optional assertion fails the gate. Informational failures are preserved without failing the gate. Filtered cases remain in coverage.

`acceptance.mode: strict` additionally requires a bound subject and evaluator context, at least one mandatory case or explicit required group, and all mandatory cases to pass. Select a fresh output directory. A case marked optional can be skipped. A required group needs at least one member and every member must pass. Snapshot updates cannot supply strict acceptance. Explicitly set `allow_retry_recovery: true` to accept a mandatory case that recovered after retry. `minimum_execution_percent` controls planned-case coverage and `minimum_trials` sets the minimum completed cohort size for the CLI. `--repeat N` accepts 1–10 and every requested trial must pass. Repeating the same deterministic case and seed measures repeatability on that case.

Use `skip_reason` to record a configured exclusion. Filters emit their own selection reason. For a platform-conditional requirement, generate and retain the intended suite and platform identity before running it. A changed suite or environment may restrict comparison eligibility. Command execution policies such as `release-gate` remain separate from outcome policy and are still applicable.

## Portable evidence

`eval-receipt.json` follows the [receipt schema](../schema/eval-receipt.schema.json). It binds the run ID, suite ID, exact suite definition bytes, the sibling `last_run.json`, gate, coverage and identity. A CLI invocation admits its suite definition once. Edits during a run apply to subsequent invocations. The [full run](../schema/eval-run.schema.json) preserves case hashes, attempts, lifecycle, selection and the outcome policy. `evaluation-result.json` stays a sibling workflow-control projection. Use `--artifact-checksums` and verify the manifest to check the bytes of each declared artifact, including the receipt. Use `verify-receipt` to check the observations and their external evidence. A custom summary channel requires an existing parent directory and a path distinct from the suite, identity and subject-context inputs and reserved output artifacts.

Use `--identity identity.json` and the [identity input schema](../schema/eval-identity.schema.json) to supply a workspace-relative subject path, SHA-256 and a stable subject ID. Optional `repository`, `git_commit` and `dirty` record source provenance. For strict mode include `environment_sha256`, `runtime_sha256` and `oracle_sha256`. `dataset_sha256` and explicit experiment, treatment, seed, provider, model and execution-mode IDs are available. `runledger_id`, `watchdog_trace_id`, `workcell_run_id` and `workflow_run_id` are foreign keys. Eval never infers these identities. For independently checkable context descriptors, list their paths/digests in `evidence` too.

Each evidence item supplies `path`, `sha256` and `kind`. `immutable` verifies identical bytes before and after the trial, for example captured replay inputs. `fresh` requires the target to be absent at preflight and to match its digest at finalization. Receipt verification checks the recorded subject, context digests, links, and evidence entries against the same identity rules used at admission. Use runner-owned per-trial workspace paths for fresh outputs. Files use relative paths beneath the current workspace, no symlink traversal, and a 16 MiB digest bound. For larger assets, bind a manifest generated by a trusted external harness. A strict external-evaluator assertion verifies the digest of the report bytes it actually reads, in addition to the run's evidence checks.

Run verification from the same workspace root or a relocated bundle with the same relative evidence layout.

```sh
kujo run --isolated-imports /path/to/eval/main.kujo verify-receipt out/eval-receipt.json --sha256 EXPECTED_RECEIPT_DIGEST
```

Supply a digest from a trusted independent channel to detect rewriting of the receipt itself. An unpinned verification detects inconsistent or corrupted artifacts. Verification checks acceptance policy types, lifecycle operations, cancellation and execution error counts. It reconciles repeated trials with their flattened observations and recomputes the verdict. Receipt wall time must match the saved run. Unobserved token counts and cost remain null in this receipt version. Byte integrity establishes neither authorship nor truthfulness. Verify evidence in a stable, access-controlled workspace. Eval runs trusted suite commands with host permissions. Use Workcell or another isolated runner for untrusted candidate code.

## Execution planning and prefetch

A dry run reports cases eligible under the current selection and lists selected dependents with unavailable prerequisites in `blocked_test_names`. Eligibility assumes the planned prerequisites pass when they run. Prerequisites excluded by filters stay excluded. A failed case cleanup blocks its dependents while preserving the assertion outcome. With `stop_on_failure`, Eval stops scheduling later cases after a case lifecycle failure.

Dry runs apply the same command and path allowlist preflight as live runs for the selected policy stage. They forecast scheduling without executing hooks or assertions. Acceptance policy fields must use the documented names. Each case contributes at most once to each required group, even when the source definition repeats a group name. The public `run_suite` API records one trial and reports an inconclusive verdict if a minimum greater than one prevents acceptance. Use CLI `--repeat` for a multi-trial cohort.

With `--dry-run --json`, the plan includes the effective output and snapshot directories, summary channel path, policy stage, acceptance settings, and requested trial count. Coverage uses every suite case as its denominator. The maximum execution percentage assumes every eligible case finishes its assertion. The plan identifies known blockers such as insufficient coverage or trial count, missing strict identity fields, strict snapshot updates, a previously used strict output directory, or a conflicting summary channel.

Add `--verbose` to include case IDs, scheduling reasons, and unavailable prerequisites in the JSON plan. A successful exit means Eval built the plan. Check `known_blockers` before proceeding. Live execution verifies the identity's artifact bytes and produces the gate verdict.

Parallel prefetch admits at most 32 MiB of observed file sizes. Files outside the cache budget use ordinary reads. Prefetch reads selected cases and the mixed scheduler stays serial when a snapshot update can change subsequent observations.

## Comparisons and baselines

```sh
kujo run --isolated-imports /path/to/eval/main.kujo baseline before/last_run.json baseline.json
kujo run --isolated-imports /path/to/eval/main.kujo compare baseline.json after/last_run.json --json
kujo run --isolated-imports /path/to/eval/main.kujo compare baseline.json after/last_run.json --summary-only
```

Baselines retain the recorded result and a digest. Replacement requires a prior baseline envelope and `--previous-sha256`, and archives the validated previous bytes at a digest-suffixed sibling path. If that path already exists, the archive bytes must match the requested digest before replacement can proceed. A POSIX publication lease serializes writes to the same baseline. Retain the digest-addressed prior version with its receipt. Compare reports per-case transitions and added, removed or changed definitions. Outcome-only changes can yield both improvement and regression with identical totals.

| Eligibility | Interpretation |
|---|---|
| `strictly_comparable` | Matching suite bytes, selection, complete trial counts and declared execution controls. Both runs identify the same subject family and record environment, runtime and oracle digests. Candidate bytes can change. |
| `compatible` | Matching suite and selection with incomplete subject or environment, runtime and oracle identity. Assess equivalence separately. |
| `partially_comparable` | Changed suite, context, selection, cohort size or execution controls, including worker limits, seed, snapshot-update mode, provider, model, live/replay mode or treatment. Cancelled runs, incomplete cohorts, and runs that did not verify their declared subject or evidence also qualify. An inconclusive or unrecorded gate limits comparability. If the suite identity and digest match, conflicting case definitions or an unexpected change in case population limit comparability. Case transitions remain visible without an improvement or regression verdict. |
| `incompatible` | Different stable suite or subject identity. |
| `legacy_unverified` | Missing modern suite/definition identity. Aggregate counts and available rows are descriptive. |

`compare` exits 0 when it successfully produces a comparison, including an incompatible comparison. Automation must inspect the eligibility and case transitions. Files must contain saved run data, a baseline envelope, or recognizable legacy run counts. Portable projections and artifact manifests are separate formats. Modern comparisons and baseline creation reject incorrect case or trial identities, contradictory outcome flags and totals that disagree with case observations. Invalid input exits 2. See the [migration guide](MIGRATION.md).

`run_a.verdict` and `run_b.verdict` expose the recorded gates, with `null` when a recognized verdict is unavailable. Check them even when every recorded case is unchanged. `case_change_counts` counts added, removed, changed-definition, outcome-changed and unchanged observations across case IDs and trials. An aggregate-only historical input supplies no case observations. `--summary-only` omits the `cases` array and keeps all other comparison fields and exit behavior. Use the full result to identify individual cases.

The CLI uses a POSIX publication lease for output directories and baseline updates. Readers must verify complete receipts. Shared or hostile filesystems require a controlled runner.
