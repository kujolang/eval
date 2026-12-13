# Eval comparison verdicts and compact output

Repository `kujolang/eval`, branch `main`. Baseline `b4fcc19368dc7bfaf0c611f06f6818665cbedfd0`. Implementation `e1d4e2f425312d34ecb8e0f87e6c9936ed54db5d`. Eval compares case observations from saved runs or frozen baselines. This pass followed the saved gate verdict and declared comparison context through that path. Timing-test follow-up `8afc690515edf8ef020b55fae6cfaee76610728d`. It builds on the previous [comparison attribution hardening](release-comparison-attribution-hardening.md).

| ID | Priority | Finding | Correction and evidence |
|---|---|---|---|
| C1 | P0 | A run that recorded a case failure and then failed teardown could be declared a compatible regression. Comparison also attributed changes when the modern result omitted its gate. | Limit eligibility for inconclusive or unavailable modern gates. Keep recorded case transitions and expose both gate verdicts. Baseline controls showed false attribution with both a real teardown failure and a missing gate. |
| C2 | P1 | When a standard comparison digest and an additional digest changed together, the standard field masked the additional context change. | The difference list now includes the standard field and `comparison_context`. The independent fixture changes both in saved results. |
| C3 | P2 | Automation could only obtain comparison eligibility by retrieving every case row. | `compare --summary-only` skips building the rows and retains the gate verdicts, eligibility, and complete transition counts. An independent fixture checks parity with the full response and invalid-input handling. |
| C4 | P0 | Both hosted contract jobs failed because a fast check could legitimately report zero whole milliseconds. The test classified this as missing timing. | The test requires a nonnegative integer for the fast case and verifies a known delay separately. Replacing the suite duration with zero in a disposable mutant failed the delayed control. |

The comparison envelope and default case rows remain available. The default and compact views add recorded gate verdicts and case transition counts. Unavailable gate verdicts are `null`. Comparability incorporates those verdicts without synthesizing a gate from aggregate counts. Exit 0 still means the comparison was produced. Exit 2 still means admission failed. The change leaves suite definitions, baseline storage, receipts, environment variables, runtime pin and package dependencies in place. [Comparison reference](../ASSURANCE.md#comparisons-and-baselines) · [Independent controls](../../tests/qualification/qualify.py)

## Performance

Compared the same two CLI-generated, 1,000-case saved runs on Kujo 1.10.0. All 1,000 observations changed outcome. Each arm had one warm-up and five timed runs in rotating order on the same host. CLI startup, read, validation, comparison, serialization and stdout capture are included. The complete responses matched the baseline after removing the newly added metadata. The compact response matched every field of the new full response except the omitted case rows.

| Mode | Elapsed samples (s) | Median (s) | Stdout bytes |
|---|---|---:|---:|
| Baseline full | 0.5930, 0.5882, 0.6826, 0.6466, 0.6444 | 0.6444 | 90,223 |
| Candidate full | 0.6555, 0.7216, 0.7122, 0.6354, 0.6012 | 0.6555 | 90,362 |
| Candidate compact | 0.6196, 0.6993, 0.6294, 0.6617, 0.5859 | 0.6294 | 462 |

Compact output reduced stdout by 99.5% against the candidate's full output. Timings overlapped. Input indexing and validation still run in compact mode, and this measurement does not estimate peak memory or model tokens.

## Checklist coverage

| Phases | Evidence and disposition |
|---|---|
| 0–2 | Reviewed the prior comparison and history audits, comparison CLI and module, outcome finalization, receipt reader, baseline envelope, and release gates. Reused the case index and existing traversal. |
| 3–4 | Measured matched large-output runs and compared results. Compact mode skips retaining per-case projection rows. The existing input size bound remains in force. |
| 5–6 | Added progressive disclosure using the existing summary option. The compact surface reports eligibility, gate verdicts and counts without rerun or replay. No inference or token charge was part of this run. |
| 7–9 | Verified operational outcomes and missing evidence separately from product assertions. A saved run's gate is recorded evidence. Receipt verification remains the independent artifact integrity check. The compare path reads both inputs without changing files, leases, or scheduling. |
| 10–12 | Verified the public module, CLI, legacy aggregate compatibility, and existing attribution controls. No dependency changes. |
| 13–16 | Registered independent regression fixtures in the existing release script, checked CLI documentation, and preserved legacy behavior and baseline support. |
| 17–18 | Implemented the corrections and ran qualification from clean checkout. |

## Verification

- `python3 tests/qualification/qualify.py --source-root "$BASE" --kujo "$KUJO_BIN" --only <fixture>` reproduced the two false-attribution cases and incomplete context reporting. Compact output was unavailable on the baseline.
- A focused run of 12 independent fixtures passed on the implementation, including both valid regression and legacy input controls.
- A VM/interpreter CLI check produced byte-identical full and compact JSON on a two-case comparison.
- Historical compatibility sampled 12 checksum-matched, case-preserving files from 12 distinct project labels. The sample uses the first readable, digest-matched result for each distinct label in the retrospective's run-marked inventory, stopping after 12 labels. Comparing each file against itself on both revisions preserved the descriptive `legacy_unverified` classification, full case rows, and exit 0. The compact projection matched the candidate's full result outside the case array. Neither arm executed historical definitions. [Historical evidence IDs and digests](../qualification/release-comparison-summary-history.json)
- `KUJO_BIN="$KUJO_BIN" bash scripts/release_quality_gates.sh` passed at both the baseline and the comparison implementation with the pinned Kujo 1.10.0 runtime. Independent qualification was 169/169 before and 173/173 after. The comparison implementation receipt SHA-256 is `ed81c79019a962ab919b9dae17b3a83df269e134a8d93bbfb236783a38ce4b85`. The optional human signoff gate was skipped.
- `KUJO_BIN="$KUJO_BIN" "$KUJO_BIN" test-run tests/<suite>_tests.kujo -v` passed all 404 native tests. The contract suite with the timing-test fix passed all 152 tests, and the snapshot storage suite passed with `kujo run` in both runtime modes.
- The baseline's hosted Linux and macOS contract jobs each failed the same single timing assertion. The revised assertion passed both a full local contract run and an isolated positive control. A disposable zero-duration mutant failed the isolated qualification as expected. [Linux baseline job](https://github.com/kujolang/eval/actions/runs/49142763676/job/151171276016) · [macOS baseline job](https://github.com/kujolang/eval/actions/runs/49142763676/job/151171276298)

The audited behavior needs no downstream source changes. Hosted CI and human release signoff remain part of the release process.
