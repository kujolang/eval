# Eval cached evidence and summary hardening

This pass began on clean Eval `main` at `92d5eb4a12ed50416718b808ccbb34139446be16` and qualified implementation `aedee8a30d231c60e4d7f34487d6fdb9a9af0757`. It followed recorded results into cached reports, failed-case selection, receipt verification, and machine summaries. The original release gates passed. Five additional independent controls exposed gaps on the starting revision. [Verification receipt](../qualification/release-cached-evidence-hardening.json) · [Previous report audit](release-report-hardening.md)

## Findings

| ID | Priority | Observed defect | Correction and evidence |
|---|---|---|---|
| C1 | P0 | Cached reporting and failed-case selection checked the run digest but accepted a receipt from a different run when that digest matched. | Both paths share the receipt verifier's schema, digest, identity, gate, and coverage binding checks. Both reject a mismatched receipt before reusing the run or executing a hook. |
| C2 | P0 | Receipt verification checked the canonical outcome counts but accepted inconsistent top-level totals used by reporting. | The verifier compares passed, failed, skipped, and total against the observed case rows. The independent control rejects a receipt that summarizes a skipped case as a pass. |
| C3 | P0 | Cached reporting could remove manifest checksums or reissue checksums for changed retained artifacts. | A previously checksummed output keeps checksums enabled. Eval validates the last run, history, and portable result against the prior checksums before writing reports. It carries validated digests forward. The control verifies path aliasing and both changed and missing retained evidence. |
| C4 | P1 | Cached machine summaries lost outcome counts, trial counts, rates, and the paths to the saved run and receipt. | The cached summary republishes these values. A two-trial fixture compares both machine summaries field by field. |
| C5 | P1 | Compact terminal output reported only the planned pass rate. A run with no executed assertions showed a numeric planned rate without the missing executed rate. | The compact summary prints both rates and uses `n/a` for the missing executed rate. The control checks filtered and fully executed cases against structured output. |

## Compatibility and scope

No CLI flags, result schemas, environment variables, dependencies, or package versions changed. Machine summaries gain the same fields that live-run consumers already see. Legacy runs without receipts can still be read. Formatting-only reports repair derived files, such as an outdated Markdown report, while retaining the hashes for the saved run, history, and portable projection. A checksum confirms bytes against a retained digest. Obtain the expected digest from a trusted channel when checking a specific published receipt. The standalone receipt verifier still checks required subject and evidence files separately from cached reporting. [Assurance reference](../ASSURANCE.md)

## Checklist coverage

| Phases | Evidence and disposition |
|---|---|
| 0–2 | Examined the receipt verifier, saved-run admission, manifest publisher, compact summary, CLI and downstream portable contracts. Shared receipt binding avoids duplicated checks. |
| 3–4 | Reviewed repeated hashing of retained artifacts. Reused the digests already verified by the cached report. Measured cached report wall time with the same 100-case input and checked each published digest independently. |
| 5–6 | Compared live, cached, terminal and machine summaries. The compact output adds one denominator-specific field. The release workflow uses deterministic fixtures with no provider calls. |
| 7–9 | Checked byte mismatches, artifact absence, replaced receipts, path aliases and reuse under the existing output lease. The lease coordinates cooperating writers. |
| 10–12 | Checked legacy records, receipts, manifests, native assertions and independent qualification. The portable evaluation-result schema retains the existing shape. |
| 13–16 | The release quality script runs the new fixtures. Updated the existing assurance guidance and changelog. Kept the supported report formats and historical readers. |
| 17–18 | Fixed the five reproduced defects and qualified the result. Exact commands, counts, and timing samples are in the receipt. |

## Verification

The candidate passed 61 independent controls on each of Kujo 1.8.1 and 1.9.0 and all 399 native assertions on Kujo 1.8.1. The first stress attempt missed the 15-second budget at 26,334 ms. A sequential follow-up on clean checkouts passed on both the baseline at 12,993 ms and the candidate at 12,382 ms. The limits stayed in place. The first failure and both follow-up results are recorded in the receipt.

The release quality script, standalone snapshot tests in both runtime modes, and the artifact contract passed. The independent checks verified that a cached report can restore stale Markdown while preserving verified retained files. Dispatch accepted all four portable outcomes. Paperclip passed all 18 targeted assertions.

A matched 100-case cached report measured median wall times of 2,149.1 ms on the baseline and 1,966.1 ms on the candidate. Each arm ran once to warm up and five times in alternating order. Python independently verified every emitted checksum, and both arms reported the same case totals. The wide spread across these runs limits any speed conclusion. [Timing samples](../qualification/release-cached-evidence-hardening.json)

## Release boundary

Official publication and signoff remain separate release steps. The local checks exercise the pinned runtime and the established release checks. No downstream source change was needed. Hosted macOS and Ubuntu CI completed successfully for the starting revision. [Starting revision CI](https://github.com/kujolang/eval/actions/runs/46277321629)
