# Eval snapshot ownership and dense text hardening

This pass started on Eval `main` at `454d4e1fcbc911dd3469e5306522c40b57dbdbd2`. The engine changes are at `405c20179848a3a865f5bfdbabbac9c942d526c8`. The clean checkout qualified for this pass was `55065d1a3f9693ca7bd3b9e383534f72460902dc`. Eval runs observable checks and preserves evidence using the pinned Kujo runtime. The touched paths work offline and add no dependencies.

The retrospective's capability and gap reports identified locally mutable snapshot oracles and retained run history. The [previous snapshot pass](release-snapshot-hardening.md) addressed content fidelity, process status, and missing baselines. This pass examined filename ownership, dense text allocation, and the history view. No historical suite was executed.

| ID | Priority | Finding and evidence | Correction |
|---|---|---|---|
| S7 | P0 | Distinct snapshot names mapped to the same filename. An updating run on the starting revision could let both checks pass and overwrite the first oracle. | Share the filename mapping between storage and admission. Reject an update that aliases another declared name before setup, even when the other case is filtered out. Test a new directory, an existing baseline, an exact same-name reader, and distinct directories. |
| S8 | P1 | A 64 KiB diff could allocate arrays for every line of both snapshot inputs. The dense control allocated a median 996,036,608 bytes of peak RSS. | Split only the prefix that can contribute to the diff. Preserve the complete final visible line for equality so a difference beyond the preview remains marked as a change. Verify exact dense UTF-8 output and a long shared prefix with a later difference. |
| F1 | P1 | Counting newline-delimited records allocated one string per record. The million-record control allocated a median 519,610,368 bytes of peak RSS. | Count the byte difference after removing line feeds. Check parity against independent counts for empty, CRLF, Unicode, and dense input, plus a known incorrect expectation. |
| H1 | P1 | History mode silently ignored execution/rendering options and returned text under `--json`. Both paths were exercised against the starting revision. | Return the saved entries in the result envelope for `report --history --json`. Reject conflicting options before reading history or executing the suite. Test empty and populated history, preserved entries and rejected flags. |
| Q1 | P1 | The starting revision's [macOS CI job](https://github.com/kujolang/eval/actions/runs/48992446873/job/150689878070) timed out in the HTTP transport qualification. The fixture's last probe connected to a bound socket without a listener, and its process deadline was shorter than the runtime HTTP deadline. The log did not include the request phase. | Use a listening server that accepts the request and closes the connection without a response. Require proof that the server received the request and Eval returned an evaluator error. The harness also identifies which phase timed out. |

Snapshot filenames remain compatible. A suite deliberately sharing one logical name continues to work. Rename a conflicting logical snapshot to a distinct filename before updating. The guard is scoped to the suite and known directory paths. A shared directory used by separate suites still requires coordinated ownership. Strict acceptance continues to reject snapshot updates. The direct diff and case result contracts retain their existing size limits. No suite schema, retention behavior, policy profile, receipt schema, or ecosystem contract changed.

## Performance

Three alternated before/after samples used Kujo 1.8.1 on macOS. Both probes read approximately 3 MB per text input, with one million short lines. The external driver checked the full rendered diff against its independently generated UTF-8 prefix and compared the count against the independently expected record total. Peak RSS comes from `/usr/bin/time -l`, and wall time includes the process. The machine was heavily loaded. These paired stress results describe the fixture and cannot establish ordinary CLI latency.

| Probe | Baseline median wall | Candidate median wall | Baseline median peak RSS | Candidate median peak RSS |
|---|---:|---:|---:|---:|
| File line count | 6,598.23 ms | 490.63 ms | 519,610,368 bytes | 22,016,000 bytes |
| Snapshot mismatch | 14,732.33 ms | 3,312.36 ms | 996,036,608 bytes | 66,494,464 bytes |

Reproduce with `python3 tests/qualification/text_scale_benchmark.py --kujo "$KUJO_BIN" --baseline-root "$BASE" --candidate-root "$CANDIDATE" --output "$RECEIPT"`. The benchmark is diagnostic and does not add a timing threshold.

## Checklist coverage

| Phases | Evidence and disposition |
|---|---|
| 0–2 | Reviewed previous audits, stored snapshot contracts, CLI history and report selection, normalized config, case scheduling, file ingestion, package/runtime pins and release workflows. Shared the existing name transformation without adding another storage format. |
| 3–4 | Compared dense content on the same engine and confirmed exact output before and after. Snapshot inputs and generated diagnostics retain their size bounds. |
| 5–6 | Checked concise history projection and diagnostic size limits. JSON history retains unavailable values from storage and avoids scraping the text view. No prompt or provider path changed. |
| 7–9 | Verified snapshot admission precedes setup. The writer keeps atomic publication and existing directory and leaf checks. Inspected filter, dry run and rerun handling. |
| 10–12 | Preserved public suite syntax and snapshots. Added baseline failure controls, API boundary cases and an independent paired benchmark. Reviewed disk and runtime constraints during qualification. |
| 13–16 | Registered the new fixtures with the existing qualification gates, documented history and the snapshot naming rule, and retained the supported report and snapshot API. No cross-repository change or dead-code removal was justified. |
| 17–18 | Implemented the corrections and recorded qualification below. |

## Verification

- `python3 tests/qualification/qualify.py --source-root "$BASE" --kujo "$KUJO_BIN" --only snapshot_update_rejects_name_aliases --only history_view_modes_are_explicit --only file_line_count_preserves_records` reproduced both behavioral defects and confirmed the old record count.
- The same selection passed against the candidate on Kujo 1.8.1 and 1.10.0. The HTTP fixture passed on both versions with `--only http_checks_distinguish_oracle_and_transport_errors`.
- `kujo run tests/snapshot_storage_tests.kujo` passed on the pinned binary. `kujo run --interpreter tests/snapshot_storage_tests.kujo` passed on 1.10.0.
- `KUJO_BIN="$KUJO_BIN" bash scripts/verify_artifact_contract.sh` passed on 1.10.0. Import boundaries, README count parity, supply-chain checks, and whitespace checks passed.
- `kujo test-run tests/<suite>_tests.kujo -v` passed 403/403 native assertions on Kujo 1.8.1, across benchmark, CLI integration, contract, control contract, coverage, quality, security, stress, and Watchdog telemetry suites. On the first heavily loaded run, timing assertions exceeded their budgets on both revisions. Both passed all 14 benchmark assertions on the rerun.
- `KUJO_EVAL_CHANGELOG_BASE_REF=454d4e1fcbc911dd3469e5306522c40b57dbdbd2 KUJO_BIN="$KUJO_BIN" bash scripts/release_quality_gates.sh` passed on a clean checkout with Kujo 1.8.1. Independent qualification passed 134/134. The benchmark fixture took 43.54 ms. The medium, large, and I/O-heavy gates took 1,090 ms, 2,244 ms, and 6,373 ms against their existing budgets. The initial baseline and candidate release runs stopped when the local filesystem ran out of space. The exact candidate rerun completed after space became available. Human signoff remains outside this local gate run.
- The qualification receipt SHA-256 is `cd78ae7fe5da1cb0e7c5966848688529f19b488dae937942c7aaabdbee71b933`. The paired text scale result SHA-256 is `73083bb4a40aa4789fe27d65835aae0383b97a9038a71f17d8af60b4afb641a1`.
- Hosted CI passed on Ubuntu and macOS at the qualified revision, including the independent HTTP fixture and the mandatory release quality gates. Ubuntu also passed the pinned Docker build. [CI run](https://github.com/kujolang/eval/actions/runs/49016367976)
