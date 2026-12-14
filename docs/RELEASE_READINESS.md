# Eval assurance upgrade qualification

See the [2.0.0 release notes](RELEASE_NOTES.md) and [release candidate runbook](release-candidate-runbook.md) for the publishing checklist. The earlier performance and Paperclip outcome-handling defects were resolved in follow-up work. [Blocker verification](RELEASE_BLOCKERS.md)

The sections below retain the original qualification and release hold evidence for comparison.

## What changed

The pinned historical CLI permitted a successful exit with zero executed assertions, represented some skips as passes, omitted the unvisited tail, discarded lifecycle failures, and selected only the first result of repeated trials. Its Markdown partial pass calculation and aggregate-only comparison could mislead even when the raw evidence was correct. The [before receipt](qualification/before.json) has one passing positive control and 11 failed qualification fixtures against the earlier engine. It is evidence of those controlled behaviors rather than an estimate of defect frequency.

The upgraded engine uses an exclusive case state and a separate planned-coverage and policy decision. A strict gate binds subject bytes, declared evaluator context and independently checkable evidence. An optional environment identity makes a comparison more defensible; reading an older aggregate cannot recreate it. A fresh receipt and canonical result give downstream consumers a verifiable surface. Existing v1 results delimit execution health for workflow routing.

Eval now hashes binary artifacts under bounded workspace rules, validates language-independent external evaluator artifacts, checks numeric tolerances, compares stable case IDs, preserves attempts and performs explicit baseline replacement. Authoring guidance and executable controls make evidence selection practical without a model provider or another Kujo application.

[Implementation traceability](TRACEABILITY.md) · [Migration](MIGRATION.md) · [Security review](SECURITY_REVIEW.md) · [Integration scope](INTEGRATIONS.md)

## Acceptance evidence

Fixture names refer to the independent [qualification source](../tests/qualification/qualify.py).

| Criteria | Evidence |
|---|---|
| 1–3. All skipped, empty required selection, exclusive case states | `all_skip`, `filtered`, `strict_exclusions`, `mixed_skip` |
| 4–5. Report, JSON, terminal/process semantics and correct rates | `passing`, `mixed`, `all_fail`; native rendering, CLI and artifact contracts |
| 6–7. Stale setup and teardown errors | `setup`, `teardown`, `freshness`, `lifecycle_prefetch`, `strict_negative_absence` |
| 8–11. Trials, later failures, retries and unvisited cases | `repeats`, `minimum_trials`, `retries`, `stopped`, `interrupted_run` |
| 12–14. Swapped, removed and incompatible case populations | `swapped`, `baseline`, `incompatible_subjects` |
| 15–16. Strict identity and tamper detection | `signed_digest`, `symlink_and_binary`, `independent_release`, `concurrent_publication` |
| 17. Distinct evaluator and product failure | `missing_executable`, `interrupted_command`, `missing_input`, `external_report` and actual Dispatch projections |
| 18–20. Typed external contract and unknown measurements | `external_report`, `subjective_oracle`, `signed_digest` |
| 21–25. Standalone, non-Kujo software, deterministic AI artifact, paired application and release consumer | `non_kujo_behavior`, `model_output`, `independent_release` and [the checkout example](../examples/assurance/README.md) |
| 26. Historical compatibility | Hash-verified [native corpus validation](qualification/corpus.json) and the migration guide |
| 27. Detect deliberate regressions | [Mutation controls](qualification/mutations.json) cover skipped success, later failure and case-level comparison |
| 28. Supported runtime and workflow paths | Released local binaries, CLI smoke, native tests and documented exit migration. Hosted CI installation and official release packaging have not been exercised here. |

The native test runner counts actual assertions separately from its file-discovery/parity command. Historical validation invokes admission only. The independent release verifier recomputes mandatory case coverage and checks a known receipt digest and artifact bytes without calling Eval.

## Independent execution and compatibility

- **35/35 controls passed on each of Kujo 1.8.1 and 1.9.0.** The original 12-control baseline passed one control. All 12 passed after the upgrade. The receipts identify the exact engine source digest. The dirty-tree indicator includes the documentation and benchmark changes being prepared during this run. [Kujo 1.8.1](qualification/after-1.8.1.json) · [Kujo 1.9.0](qualification/after-1.9.0.json)
- Three deliberately mutated engine copies were rejected by the independent tests. [Mutation controls](qualification/mutations.json)
- The pinned and candidate validators each accepted **918 of 920** historical suite definitions. The final direct pass recovered 901 checksum-matched definitions. A disjoint retry recovered 17 more from exact Git bytes. Two generated definitions from a transient Dispatch worktree were unavailable for final qualification. Zero historical commands were executed. Admission does not establish historical runtime equivalence, strict-policy eligibility, execution success or release quality. [Direct pass](qualification/corpus.json) · [Retry](qualification/corpus-retry.json) · [Git checksums and revisions](qualification/corpus-recovery.json)
- The CLI smoke matrix passed for VM and interpreter modes. The README and command inventory checks passed for 29 assertion types and 16 commands. The artifact contract independently checked the manifest, checksum and portable-result fields. The fixture parity command passed 9/9 file checks. [Local verification summary](qualification/local-checks.json)

## Native execution and performance

The actual Kujo 1.8.1 runner executed **399 assertions across nine suites**. **397 passed and two failed.** The separate fixture-discovery check is excluded from that count. All 393 non-stress assertions passed. The stress suite passed four of six assertions. Its 1,000-check run took **26,572 ms** against a **15,000 ms** requirement. Its repeated-file workload took **22,179 ms serially and 27,905 ms in parallel**, missing the improvement requirement. [Native assertions and diagnostics](qualification/native.json)

The pinned historical engine also failed those same two assertions on this host. It recorded **22,328 ms** for 1,000 checks and **18,486/20,390 ms** on the serial/parallel fixture. That establishes a pre-existing budget miss. Its measurements and the matched comparison below also show additional overhead in the candidate. [Pinned stress controls](qualification/baseline-scale.txt)

In a separate warm local test with 100 identical file checks, three interleaved runs per arm on Kujo 1.8.1 gave these wall-clock medians. The timings include process startup and result publication.

| Worker count | Pinned baseline | Candidate | Relative wall time |
|---|---:|---:|---:|
| 1 | 2,983.2 ms | 4,215.8 ms | +41.3% |
| 4 | 3,010.7 ms | 4,950.3 ms | +64.4% |

The complete local release quality shell script exited 0. It measured **169 ms**, **489 ms**, and **837 ms** for its medium, large, and I/O-heavy example suites. It deferred trend analysis with one recorded point and skipped optional human signoff. Its fixture parity step is separate from the two failing native stress assertions. [Release quality transcript](qualification/release-quality.txt)

The fixture measures one repeated-file workload. It cannot isolate the cost of canonicalization, guard checks, scheduling or publication. It supplies no CPU, memory or cross-platform performance claim. Existing budgets were preserved. [Raw timings, runtime and source revisions](qualification/performance.json)

## Reproduce the local checks

From the Eval repository, select a released Kujo binary at version 1.8.1 or newer, and use a new output location for each check.

```sh
KUJO_BIN=/path/to/kujo
RESULTS="$(mktemp -d)"
python3 tests/qualification/qualify.py --kujo "$KUJO_BIN" --receipt "$RESULTS/qualification.json"
python3 tests/qualification/mutations.py --kujo "$KUJO_BIN" --output "$RESULTS/mutations.json"
python3 tests/qualification/corpus.py ~/kujo-eval-retrospective --kujo "$KUJO_BIN" --output "$RESULTS/corpus.json"
python3 tests/qualification/dispatch.py ../dispatch --kujo "$KUJO_BIN" --output "$RESULTS/dispatch.json"
python3 tests/qualification/performance.py --kujo "$KUJO_BIN" --cases 100 --output "$RESULTS/performance.json"
"$KUJO_BIN" test-run tests/stress_tests.kujo -v
```

The corpus command reads identical historic bytes from the audit sources and returns admission diagnostics only. To rerun the recovery, use the Git revisions and paths in the recovery receipt to populate a directory with SHA-256-named JSON files. Pass it as `--content-cache` with `--retry-omissions docs/qualification/corpus.json`. The validator rehashes the original and cached bytes before use. Run timing checks separately on an idle host. The Dispatch probe operates against the supplied local checkout and records its revision.

## Scope of the release claim

The repository release health check now waits for the real Eval exit and verifies its receipt. A direct positive control passed. A separate process wrote PASS summary and manifest files, then exited 2. The release check rejected it. This control tests the wrapper's handling of incomplete execution.

The paired strict example exited 1 then 0 and recorded a failed-to-passed case transition under a comparable subject revision change. The independent release verifier accepted the second result. Six generated artifact instances validated against the published schemas. [Checkout example receipt](qualification/checkout-example.json)

The portable Dispatch validator was executed against real pass, fail, blocked and error projections. Factories, Spec, Workcell, RunLedger, Lens and ShipCheck retain their existing roles. The new receipt is consumable by the tested Python release adapter. This work did not deploy the upgrade in every ecosystem integration.

At the original qualification, Paperclip's pinned adapter expected exits 0 and 1. The follow-up adapter has been tested against the existing pin and the qualified candidate. See the [integration evidence](RELEASE_BLOCKERS.md#paperclip-compatibility). The evaluator extension ingests a bounded report from a separately invoked oracle. The external runner owns that process, timeout, resource observations, setup, permissions and isolation. Eval supplies experiment and execution identifiers and exports observations for external analysis. Multi-dataset scheduling, model inference, judge calibration, holdout custody, human adjudication workflows and statistical experiment analysis remain external. Repeat cohorts share their caller's working directory. Use separate runner-owned workspaces when trials need distinct fresh outputs or subject state. No whole-suite storage transaction or forced-termination recovery guarantee was established.

The original qualification covered two released runtimes, standalone VM and interpreter execution, and the consumer tests above. For current release qualification, use the hosted Linux and macOS jobs and the Docker check listed in the [release candidate runbook](release-candidate-runbook.md). See [verification data](qualification/) for the original workstation results.
