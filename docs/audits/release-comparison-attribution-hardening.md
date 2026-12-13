# Eval comparison attribution hardening

Repository `kujolang/eval`, branch `main`. Baseline `7ac751da0c45e4895231946eed037523b9f2f462`. Implementation `59d9b87c589b7b45855256282d36928202d74da9`. This pass traced saved observations from execution and evidence finalization through the eligibility rules in `compare_runs`. It extends the [earlier comparison and evidence audit](release-cli-evidence-hardening.md).

| Priority | Finding | Correction |
|---|---|---|
| P0 | A bound subject could change during an execution that recorded a failing assertion. The run was inconclusive, yet comparison treated it as a strictly comparable regression. | Require successful recorded evidence verification when a subject is declared. Retain the case transition and mark the comparison partially comparable. |
| P1 | Changing the configured worker limit left eligibility unchanged even though the execution could use a different schedule. | Report the worker limit difference and restrict eligibility. |
| P0 | A matching suite ID and digest could conceal a changed case roster or case definition digest in saved observations. An unaffected case transition could still trigger a regression verdict for the pair. | Reconcile the case observations before settling overall eligibility. Keep the affected cases visible and suppress pair-level attribution. Declared incomplete cohorts retain their existing explanation. |
| P2 | A change to an additional comparison-context digest resulted in partial eligibility with an empty difference list. | Add a context difference label when none of the named digest fields explains the change. |

The result envelope, per-case transition labels, comparison exit codes, and receipt format retain their contracts. The difference list gains labels for these conditions. Legacy aggregate history remains descriptive. Valid subject revisions can still be compared across matching execution controls. Comparison reads the recorded evidence status. Use receipt verification to check current artifact bytes.

## Checklist coverage

| Phases | Evidence and disposition |
|---|---|
| 0–2 | Read prior audits, the run and baseline envelopes, comparison context, trial projection, receipt verification, and release tooling. Reused the existing case index and transition pass. |
| 3–4 | Paired comparisons of the same 1,000 saved cases and checked the entire normalized comparison. Case consistency checks reuse the existing traversal. |
| 5–6 | Kept compact difference labels and detailed case transitions. Assessed agent consumers through the existing JSON contract. |
| 7–9 | Exercised invalidated evidence, worker control changes, case-roster mismatches, definition differences, and added context digests. Reviewed baseline and receipt trust boundaries. File publication and concurrency paths retain their behavior. |
| 10–12 | Checked modern and legacy compatibility with independent fixtures, including a valid changed subject and a genuine regression control. The package and runtime pins remain in use. |
| 13–16 | Added regression controls to the release qualification, documented eligibility, and retained supported evidence helpers and integrations. |
| 17–18 | Implemented corrections and recorded verification below. |

## Verification

- `python3 tests/qualification/qualify.py --source-root "$BASE" --kujo "$KUJO_BIN" --only <fixture>` reproduced all four defects. Candidate controls passed on Kujo 1.8.1 and 1.10.0. The existing swapped-outcome, changed-subject, and trial-provenance controls also passed on the pinned runtime.
- Import boundary, README count, supply-chain, and Git whitespace checks passed.
- `KUJO_BIN="$KUJO_BIN" bash scripts/release_quality_gates.sh` passed at the baseline with 142/142 independent fixtures. The candidate passed with 146/146 and `KUJO_EVAL_CHANGELOG_BASE_REF` set to the starting revision. Candidate qualification receipt SHA-256 `15e6fc82119fa2ff2e9edd2e75481ad4772c791d8b2c1052e25fa691fcb18c61`. Human signoff remains outside this run.
- `kujo test-run tests/<suite>_tests.kujo -v` passed all 403 native assertions across the nine native suites. All 14 native benchmark assertions also passed on the starting revision.
- A Python subprocess driver compared the same 1,000-case saved run against itself on both revisions through `compare`. Five measured pairs after a warmup produced identical full JSON results. Median wall time was 1.45 s before and 1.31 s after. Median user CPU was 0.96 s on both. The wall samples were collected alongside local qualification.
- Hosted CI was in progress at the verification checkpoint. The hosted artifact guard passed. [Code CI](https://github.com/kujolang/eval/actions/runs/49120948293)
