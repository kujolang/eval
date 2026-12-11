# Eval publication and evidence hardening

Repository `kujolang/eval`, branch `main`. Starting revision `23c81bc89fdb67f892cb36b1ac75a26d0eccd6e0`. Verified source revision `02f9f8f1cc8f22198fb7e057214aabd5726374ca`. This pass reviewed Eval's standalone CLI, bounded workspace inputs, saved-run projections, receipt and manifest verification, report reuse, and data assertions. Dispatch consumes the portable workflow decision. ShipCheck remains an independent downstream release tool. Eval's runtime dependency is the pinned Kujo binary.

## Baseline and findings

The local release workflow passed on the starting revision. Ten added independent controls reproduced failures against that revision in disposable workspaces. The evidence receipt lists their identifiers and diagnostics. The previous [CLI hardening audit](release-cli-evidence-hardening.md) covers argument parsing, execution controls, case-aware comparison and wide-suite performance.

| ID | Priority | Finding | Implementation and reproduced control |
|---|---|---|---|
| P01 | P0 | Auxiliary retention deleted every `.bak` file in the output directory, including operator evidence. | Restrict pruning to regular backups of known Eval artifacts. `preserve_unowned_backups`. |
| P02 | P0 | A custom machine-summary destination could replace the suite or other control metadata used by the same run. | Reject paths that resolve to the controlling suite, identity or subject-context files before hooks. `summary_channel_preserves_control_inputs`. |
| P03 | P0 | Non-object identity JSON was discarded, and malformed or duplicate workflow IDs could pass into a result. | Validate those inputs before suite execution. `reject_invalid_context_options`. |
| P04 | P0 | Receipt verification accepted a strict receipt with a malformed oracle identity when the receipt and saved run agreed on the same malformed field. | Re-admit stored context, subject, links and evidence through the identity contract. `receipt_identity_structure`. |
| P05 | P0 | Cached reporting changed report and summary bytes while leaving the portable result's evidence references pointed at older bytes. Reference IDs also repeated when a later run reused the same filenames. | Refresh references from the actual renders. Bind new IDs to the subject, kind, location and digest. Preserve evaluation identity and the receipt. `cached_projection_integrity`. |
| P06 | P0 | Cached reporting could publish contradictory portable verdicts and check counts when artifact checksums were disabled. | Compare the modern portable projection with the selected saved observations before writing. `reject_inconsistent_cached_projection`. |
| P07 | P0 | A checksummed manifest did not include the receipt. It could report success after the receipt changed. | Publish receipt before manifest and retain its verified checksum across cached reports. Upgrade older manifests on the next render. `manifest_binds_receipt`. |
| P08 | P1 | Alternate spellings of a filesystem path inflated the manifest's verified artifact count. | Reject duplicate canonical paths while retaining declared checksum spelling. `manifest_rejects_path_aliases`. |
| P09 | P0 | Baseline replacement accepted unrelated JSON if its previous digest matched. | Require a current baseline envelope. Bound reads through the runtime and hash source bytes for archiving only when replacing. `reject_non_baseline_replacement` and existing archive controls. |
| P10 | P0 | Command-produced JSON silently ignored a tolerance accepted by file JSON checks. | Share typed numeric comparison and configuration validation. Avoid overflow when comparing opposite-sign integers. `numeric_tolerance_parity`. |

## Compatibility and trust boundaries

The existing command names, result and configuration schemas, runtime pin, and environment variables remain available. The manifest adds a receipt member. New evidence reference IDs are opaque. The cached report keeps the original result ID, evaluator, subject, decision, timestamps and receipt and updates the references to derived artifacts. Users can recover an older valid baseline through its archived bytes. The migration and assurance guides describe the stricter inputs and replacement guards.

Run and report publication use the existing output-directory lease. Baseline replacement uses its target lease. The manifest covers artifact bytes and the receipt verifier checks observations and declared identity. Authenticity requires a trusted digest or trusted provenance. Suite commands retain the host permissions of their runner. Audit qualification used deterministic local fixtures with independent Python checks.

The known runtime module-resolution issue when invoking Eval from a neighboring repository remains in the [earlier audit](release-thoroughness-hardening.md). The ShipCheck control uses isolated imports and a pinned runtime on PATH. This pass required no changes in downstream repositories.

## Performance and efficiency

Three timed pairs per runtime followed a warm-up pair. Baseline and candidate launches alternated. Python checked canonical run observations, retained report bytes after masking measured duration, and each declared checksum.

| 1,000-case command | Kujo 1.8.1 median before → after | Kujo 1.10.0 median before → after |
|---|---:|---:|
| Checksummed run | 1,524.8 → 1,549.4 ms | 798.4 → 779.7 ms |
| Cached report | 1,083.8 → 1,226.6 ms | 402.0 → 412.8 ms |
| Case comparison | 1,003.6 → 914.5 ms | 422.7 → 418.4 ms |
| Receipt verification | 379.8 → 374.5 ms | 348.2 → 350.1 ms |
| Manifest verification | 260.3 → 322.3 ms | 156.5 → 159.9 ms |

Cached reports perform additional portable-result and digest checks. In this workload, the pinned runtime spent more wall time on cached reporting and manifest verification. The 1,000-case comparison improved on the pinned runtime. Individual samples, source digests and the observed output parity are in the receipt.

The workload uses 1,000 independent file-existence checks against a shared file. Package installation, memory peaks, model usage and unrelated execution modes remain outside these measurements.

## Checklist and verification

| Phases | Review evidence |
|---|---|
| 0–2 | Read package metadata, CLI and configuration, current source and prior hardening and historical evidence reports. Ran the pinned baseline workflow and reproduced ten findings. |
| 3–6 | Reviewed bounded reads, repeated hashing, report regeneration, complete case evidence and compact agent summaries. Measured process wall time with paired CLI launches. |
| 7–9 | Checked input admission, retention, publication ordering, artifact path aliases, trial and receipt proofs, and output lease behavior in offline controls. |
| 10–16 | Verified CLI and version contracts, kept the existing dependencies, ran historical config admission, and checked local CI command parity and downstream integrations. No package installation or deployment formed part of this pass. |
| 17–18 | Implemented the fixes with independent regression controls and mutable-fixture tests. Qualified the completed source on both installed runtimes. |

- `KUJO_BIN=<1.8.1> KUJO_EVAL_CHANGELOG_BASE_REF=23c81bc bash scripts/release_quality_gates.sh` passed on the candidate. The baseline also passed under the default local human-signoff setting.
- `python3 tests/qualification/qualify.py --kujo <runtime>` passed 105 of 105 independent controls on Kujo 1.8.1 and 1.10.0.
- `python3 tests/qualification/mutations.py --kujo <1.8.1> --output <receipt>` detected ten of ten intentional regressions.
- `KUJO_BIN=<1.8.1> <1.8.1> test-run tests/<suite>_tests.kujo -v` passed 399 tests across 9 native suites. Both snapshot storage modes and the artifact contract passed.
- `python3 tests/qualification/corpus.py ~/kujo-eval-retrospective --kujo <1.10.0> --output <receipt>` matched 901 of 920 historical definitions, with zero admission changes and zero historical evaluations executed. 19 definitions lacked matching bytes.
- `python3 tests/qualification/dispatch.py ../dispatch --kujo <1.8.1> --output <receipt>` verified four portable projections. The isolated ShipCheck checkout control passed one selected gate assertion under the pinned runtime.
- `git diff --check` passed. Hosted CI and official release approval are separate from these local results.

[Machine-readable qualification receipt](../qualification/release-publication-evidence-hardening.json).
