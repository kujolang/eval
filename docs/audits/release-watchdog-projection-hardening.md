# Eval Watchdog projection hardening

Repository `kujolang/eval`, branch `main`. Baseline `aaccd243a1fa7fc646195e08d1838b39c284ba61`. Implementation `4fa9629e659c1dc3377eeab45676836ffc8b9340`. This pass followed retained Eval results into the optional Watchdog exporter and its downstream event normalizer. It extends the earlier [report and telemetry audit](release-report-telemetry-hardening.md). The application runtime remains pinned to Kujo 1.10.0.

| ID | Priority | Finding and evidence | Action and status |
|---|---|---|---|
| W1 | P0 | Distinct saved Eval runs on the same trace could produce identical Watchdog event IDs whenever the caller omitted a redundant run ID. The receiving adapter derives record IDs from the producer and event ID. Two actual Eval runs reproduced the collision. | Prefer the recorded Eval run ID when the caller omits an override. The same pair produced disjoint event and downstream record IDs on the candidate. Explicit correlation keeps its existing IDs. Fixed. |
| W2 | P1 | The projector required the caller to unwrap `last_run.json`. Directly passing the saved envelope could silently project an unrelated empty suite. | Accept successful saved envelopes and reject unsuccessful or malformed envelope inputs. The raw and wrapped forms project identical IDs and case results. Fixed. |
| W3 | P2 | The fixed first-99-case cap could hide a late failure even when callers wanted only nonpassing outcomes. A suite-only consumer still received an entire capped batch. | Add a caller-selected bound between 0 and 99 and an opt-in nonpassing projection. Preserve the full suite verdict and count filtered and truncated observations separately. Fixed. |

The native event schema, existing trace/run ID hashing formula, default case order and 100-event batch bound remain in use. Legacy results without a run identity still use the previous fallback and identify its source as `legacy_default`. Supply distinct correlation run IDs when forwarding such results into a shared trace. A saved result without an override can produce corrected IDs on re-export. No CLI, suite schema, artifact format, network operation or runtime dependency changed. Neither Watchdog nor another downstream repository needs source changes. [Integration contract](../INTEGRATIONS.md#watchdog-projection)

## Performance and output

Used two real CLI-generated runs of a 1,000-case file suite with one failure at the last position. Warmed up each arm while checking behavior, then ran five samples in rotating order. Wall time includes Kujo startup, reading the same saved run, projection, the downstream native adapter and stdout capture. Bytes are the projected JSON line only, including the newline.

| Projection | Samples (s) | Median (s) | Events | Projected bytes |
|---|---|---:|---:|---:|
| Baseline default | 0.5948, 0.6385, 0.6442, 0.5366, 0.5521 | 0.5948 | 100 | 59,547 |
| Candidate default | 0.5655, 0.5383, 0.5752, 0.5204, 0.5144 | 0.5383 | 100 | 62,891 |
| Candidate nonpassing | 0.2884, 0.2653, 0.2909, 0.2763, 0.3833 | 0.2884 | 2 | 1,492 |
| Candidate suite only | 0.1923, 0.2082, 0.1858, 0.1831, 0.1559 | 0.1858 | 1 | 819 |

The default candidate includes the actual run ID on each event, which explains most of its larger response. The default timing ranges overlap. The nonpassing view kept the late failure and the suite verdict. The suite-only view kept the verdict. Complete evidence remains in the saved result. Peak memory and token usage were outside the measurement.

## Audit coverage

| Phases | Evidence and disposition |
|---|---|
| 0–2 | Reviewed prior audits, saved result layout, metadata normalization, the optional Eval telemetry export, and the Watchdog consumer's schema and ID derivation. |
| 3–4 | Measured matched saved inputs. Default mode examines at most the requested rows. Nonpassing mode examines the retained cases and constructs only eligible events within the bound. |
| 5–6 | Exercised compact output and preserved the full evidence trail. Telemetry continues to omit observations such as command content, paths, diffs, prompt data, and token or cost estimates. |
| 7–9 | Tested malformed input, stable IDs under selection, separate identities in a shared trace, stable order, and preservation of a late failure. The projection performs no writes, replay, retries, or scheduling. |
| 10–12 | Kept existing event and CLI contracts. Verified against the installed runtime, Watchdog schema and the current native adapter source. |
| 13–16 | Added permanent controls to the existing native suite and hosted job. Documented the compatibility fallback and configuration. Preserved the existing runtime pin and implementation boundaries. |
| 17–18 | Applied and qualified the changes below. |

## Verification

- `kujo test-run tests/watchdog_telemetry_tests.kujo -v` reproduced the same-trace collision and ignored selection on the baseline. All four telemetry tests passed on the implementation.
- The offline integration probe passed the actual projections through Watchdog's native-event Draft 2020-12 schema and `watchdog_native_batch_normalize` at Watchdog revision `53f9a8a9cea7c9d32d6426adfb0a190664a850bd`. The adapter accepted default, nonpassing, and suite-only output, and preserved unknown usage and cost. No telemetry was sent. A direct Kujo VM/interpreter probe produced matching event IDs for the same saved result.
- The baseline's `KUJO_EVAL_CHANGELOG_BASE_REF=ccf0108 KUJO_BIN="$KUJO_BIN" bash scripts/release_quality_gates.sh` passed with 176 of 176 independent fixtures. An early integration probe temporarily left untracked scratch files in that checkout, so its receipt marks the tree dirty. The recorded source digest was independently recomputed from the committed entry point and source modules and matched the qualification receipt. The final integration probe ran in its own scratch directory.
- `KUJO_BIN="$KUJO_BIN" "$KUJO_BIN" test-run tests/<suite>_tests.kujo -v` passed all 406 native tests. `kujo run tests/snapshot_storage_tests.kujo` and `kujo run --interpreter tests/snapshot_storage_tests.kujo` both passed.
- `KUJO_EVAL_CHANGELOG_BASE_REF=aaccd24 KUJO_BIN="$KUJO_BIN" bash scripts/release_quality_gates.sh` passed all automated gates on the clean implementation checkout, with 176 of 176 independent fixtures. Qualification receipt SHA-256 `e5c5de78f8d70d0d065794873a57acaef7fd0255aaf60ff170fe22e4b93c8421`. The Git artifact guard and whitespace checks passed. The release script's optional human signoff remains pending.
