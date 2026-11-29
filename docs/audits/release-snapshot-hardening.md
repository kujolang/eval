# Eval snapshot evidence hardening

This pass began on clean Eval `main` at `099aa25e9f1bfec05232815036efafad1464f178` and qualified implementation `81e422c15d2a0bd9f998666ca844957da1190447`. It traced snapshot assertions from literal input and process output through the stored baseline, strict policy, and result classification. The original release script passed. Six additional independent controls each exposed a defect on the starting revision. [Verification receipt](../qualification/release-snapshot-hardening.json) · [Previous evidence audit](release-cached-evidence-hardening.md)

| ID | Priority | Observed defect | Correction and evidence |
|---|---|---|---|
| S1 | P0 | Literal input was trimmed. A candidate differing only in whitespace could pass. Empty literal snapshots could not be evaluated. | Compare literal text exactly. The control uses padded, empty, and whitespace-only observations and checks a whitespace-only regression. |
| S2 | P0 | Snapshot checks could pass after their producer exited nonzero. Update mode could write a failed producer's stdout into the baseline. | Require exit 0. Preserve exit information and keep the previous baseline on failure. The control also verifies a successful producer. |
| S3 | P0 | Strict mode and the writer recognized different update values. A string such as `"1"` could leave the strict run with rewritten evidence. | Share update parsing. The control checks supported strings, a boolean, and the CLI option, then verifies that standard mode can still update. |
| S4 | P1 | A missing line could be displayed as unchanged when the corresponding line was empty. | Compare line presence before comparing text. A control verifies insertion and removal of a trailing empty line. |
| S5 | P0 | A missing baseline looked like a candidate mismatch, obscuring the absence of the oracle. | Preserve the baseline diagnostic and return evaluator error for missing or unreadable baselines. Assertion failures still represent actual differences against a baseline. |
| S6 | P1 | The shipped agent example and 11 of 33 snapshot case rows in the historical versioned inventory declared a file path. The check ignored that source. | Snapshot checks can read a bounded workspace-relative artifact under the existing path policy. The fixture checks an admitted path, a denied path, a missing input and a symlink leaf. The shipped example was run on a disposable artifact. |

The historical count comes from the `check` and `parameter_keys` fields in `data/evaluation-cases.jsonl` from the retrospective. It counts versioned rows. This check read the inventory without executing historical commands.

The public snapshot filenames, limits, and CLI flags retain their existing forms. Literal fields are byte-preserving UTF-8 text. In standard mode, boolean `true` is now supported alongside the existing string update options. Tests that deliberately treated absent snapshots as assertion failures now receive the incomplete evaluation status. A failed command cannot provide a snapshot observation. Snapshot comparison still uses the configured runner's snapshot directory and command redaction policy. Keep baseline custody and any required digest bindings in the release workflow. [Snapshot reference](../eval-suite-reference.md)

## Checklist coverage

| Phases | Evidence and disposition |
|---|---|
| 0–2 | Traced the public check inventory, configs, snapshot API, command runner, outcomes, CI and portable consumers. Shared one update parser between admission and execution. |
| 3–4 | Checked snapshot read and diagnostic caps. Paired identical in-process diffs and compared the complete output against independent Python expectations. |
| 5–6 | Preserved existing diagnostic limits and exported outcomes. Commands require no model or provider. |
| 7–9 | Verified strict update rejection, failed producer behavior, missing baseline status, byte-level comparison and existing atomic storage. File ingestion uses the runtime's bounded regular-file reader. |
| 10–12 | Ran focused assertions, independent controls on both released runtimes, existing native suites, snapshot storage under both execution modes and portable consumer checks. |
| 13–16 | The existing independent harness includes the regressions in release qualification. Updated the suite reference, qualified the existing file-based cookbook pattern and example and left dependency and packaging configuration alone. |
| 17–18 | Applied all six fixes and recorded the qualification and matched measurements in the receipt. |

## Verification

All 399 native assertions passed on Kujo 1.8.1, including all six stress controls. The standalone snapshot storage fixture passed in VM and interpreter modes. All 67 independent controls passed on each of Kujo 1.8.1 and 1.9.0. The release script and artifact contract passed. Dispatch accepted four portable outcomes and Paperclip passed 18 targeted assertions.

The shipped agent example created and then compared a byte-identical snapshot on a disposable JSON artifact. Separate process checks rejected an artifact one byte over the read limit and verified that empty literal content takes precedence over other configured sources.

Ten in-process comparisons of a 1,600-line changed snapshot took a median of 413 ms on the baseline and 396 ms on the candidate. Both emitted the same 44,824-byte diff, independently reproduced in Python. Each arm ran one warm-up and five alternating timed samples. The samples measure that workload. [Verification receipt](../qualification/release-snapshot-hardening.json)

## Release boundary

The starting revision passed hosted CI on macOS and Ubuntu. Official release approval and publication remain separate. [Starting revision CI](https://github.com/kujolang/eval/actions/runs/46280192264)
