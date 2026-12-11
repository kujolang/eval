# Eval report and telemetry hardening

## Repository and baseline

Repository `kujolang/eval`, branch `main`. The audit started at
`2825653911bc421f1101c312334cdf4749f1219a` and used an isolated worktree.
The implementation ended at `3cf21ac60552eb075031e25175766029369a6e8d`. Eval runs checks through
Kujo and exports evidence for release gates, report consumers, and Watchdog.
The repository runtime pin remains unchanged. The default local verification
used Kujo 1.8.1.

The baseline worktree ran the release gate against the starting revision.
An independent JUnit and TAP control showed that a failed suite could be
rendered as all passing, even with a canonical failed verdict. A separate
projection check showed identical Watchdog event IDs for two different traces.

## Findings

| ID | Priority | Finding and evidence | Action and status |
| --- | --- | --- | --- |
| RP-01 | P0 | JUnit and TAP derived acceptance from visible cases when the canonical aggregate failed without a failing visible case. Cached reports and cohort metadata can carry such an aggregate. | Add a synthetic gate error for the failed aggregate. Treat a malformed case collection as inconsistent evidence and normalize unknown outcome labels. Independent XML parsing and TAP assertions verify the corrected output. Fixed. |
| RP-02 | P1 | Incremental Markdown section signatures omitted rendered total, timestamp, and parallel flags. The failed-details signature selected rows using the legacy boolean. | Sign the omitted fields and use the renderer's state selection. Bump the report renderer version so old cache metadata is refreshed. Verify a timestamp-only change marks the summary. Fixed. |
| RP-03 | P1 | Report filenames used substring detection for extensions and accepted path components. | Validate a single filename before creating the output directory and add the extension by suffix. Verify the report and cache share a valid name. Fixed. |
| RP-04 | P0 | The GitHub step summary exporter replaced earlier step output and inferred the success icon from a count of failed visible cases. | Append each section and use the canonical verdict for its icon and status. Keep the suite heading on one line. Verify existing step output is preserved. Fixed. |
| WD-01 | P0 | Watchdog identifies records by producer and event ID. Eval's default run ID produced the same IDs for distinct traces, and the event cap left individual names unbounded. | Include trace and run in the deterministic event key, reuse its digest, validate text identifiers, and project overlong labels as digests. Tests cover distinct traces, repeatable IDs, malformed trace inputs, and multibyte labels. Fixed. |

## Compatibility and performance

Markdown, JUnit, TAP, and Watchdog event schemas retain their existing field
definitions. JUnit and TAP now count the synthetic gate error when a passed
visible case list omits a failed aggregate. Incremental report caches rebuild
on first use of renderer version 3. Direct report API callers supply a bare
filename and use the output directory argument for location. GitHub step
summaries append an Eval section. Re-emitting historical Watchdog observations
can produce new IDs because identity now includes the trace. The 99-case cap
remains in place and labels wider than 160 UTF-8 bytes become digest references.

No workflow config, dependency, or runtime pin changed. No throughput, RSS, or
token reduction was measured. Labels have an explicit maximum width and
event ID generation now hashes each event key once. The release gate's
timing budgets remain unchanged.

## Audit coverage

| Phases | Evidence |
| --- | --- |
| 0–1 | Read repository instructions, release CI, runtime pin, prior qualification, suite policy, and all applicable hardening phases. Ran the baseline gate and local behavior controls. |
| 2–4 | Inspected report cache projection, file output, snapshot read and diff limits, prefetch admission, and Watchdog event construction. Reused existing string and outcome helpers. |
| 5–6 | Inspected CLI compact evidence, retained report artifacts, retry outputs, and Watchdog projection. Kept full evidence in Eval and bounded exporter metadata. |
| 7–9 | Reviewed fail-closed gate rendering, bounded file reads, policy inheritance, publication leases and atomic report writes. Tested malformed case collections and stable cross-trace identities. |
| 10–13 | Reviewed portable JUnit/TAP consumers, Watchdog's native adapter and producer uniqueness, package manifest, release workflow, and independent qualification assertions. Added coverage to existing gates. |
| 14–16 | Updated the changelog, assurance contract and integration guide. Preserved supported renderers, legacy receipt handling, and runtime compatibility. |
| 17–18 | Implemented the findings above and ran the verification below. |

No changes are required in adjacent repositories. Watchdog's native adapter
already accepts trace-scoped event IDs.

## Verification

The full local gate passed with the pinned Kujo 1.8.1 release:

```sh
KUJO_BIN=<kujo-1.8.1> KUJO_EVAL_CHANGELOG_BASE_REF=2825653 \
  bash scripts/release_quality_gates.sh
```

- Independent qualification passed all 119 cases. The new failed-aggregate
  control failed on the baseline and passed on the candidate.
- Fixture output parity passed all ten fixture suites in VM and dual modes.
  The startup, medium, large, and I/O-heavy benchmark observations were
  44.25, 249, 1,075, and 933 ms. The corresponding budgets were 600, 3,000,
  8,000, and 12,000 ms.
- `kujo test-run tests/<suite>_tests.kujo -v` passed 403 assertions across
  contract, coverage, CLI integration, control contract, Watchdog telemetry,
  security, quality, stress, and benchmark suites.
- `kujo run tests/snapshot_storage_tests.kujo` and
  `kujo run --interpreter tests/snapshot_storage_tests.kujo` passed.
- `bash scripts/verify_artifact_contract.sh`, the import and supply-chain
  checks, inventory freshness, docs command parity, and `git diff --check`
  passed. Kujo 1.10.0 also passed the failed-aggregate and cache-version
  qualification controls and both Watchdog telemetry tests.
- The unchanged baseline passed qualification and reached Gate 13, which
  flagged the latest existing benchmark-test change for missing changelog
  coverage. The candidate passed that gate with its own changelog entries.
  The optional human publishing signoff stayed disabled.

## Remaining work

- **P0 and P1:** No unresolved findings identified in this pass.
- **P2 verification:** Linux Docker and the hosted macOS/Linux jobs are separate from this local gate.
- **Needs more evidence:** Measure large snapshot and report workloads before changing their retained output or memory behavior.
