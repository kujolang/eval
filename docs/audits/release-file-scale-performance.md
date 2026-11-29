# Eval file stress performance

This pass began on clean Eval `main` at `edaf87aaf51e20a610a3ee1322ab298a4f9d74a7`. Engine changes are in `015efc0` and the verified publication changes end at `39865903cc898c885d77eb710848b9295703cba0`. The workload is the existing 1,000-entry file stress suite. Every entry checks the existence of `kennel.toml`. [Original test](../../tests/stress_tests.kujo) · [Verification receipt](../qualification/release-file-scale-performance.json)

| ID | Priority | Measured source of overhead | Correction |
|---|---|---|---|
| S1 | P1 | The pinned VM microprobe measured 575 ms for 1,000 imported normalization calls, 80 ms for 1,000 local calls, and 28 ms for 1,000 file existence probes. The baseline's initial 1,000-case diagnostic measured 4,862 ms in admission and 8,832 ms in execution. | Normalize common case fields directly during admission. Retain the established coercion for optional string-form numbers and default handling. |
| S2 | P1 | The existing file fast path crossed module boundaries for each probe, case identity and verdict input. | Batch ordered, quiet, unfiltered existence checks and bind case identities in one call. Keep each filesystem probe, canonical row, attempts, error handling, and case-definition digest. Cases requiring progress output, filters or other check types continue through the general fast-path execution. |
| S3 | P1 | Initial tracing after the engine change measured about 6.1 seconds in the CLI failure-name scan, and a pre-publication optimization run took 16.75 seconds end to end. | Traverse completed rows directly, read canonical fields with native access, assemble Markdown rows before joining, and reuse the exact saved JSON for stdout. |

## Contracts and scope

The current run, report, configuration, receipt, and portable projection formats retain their existing contracts. The optimized existence batch preserves author order and explicit skips. File-policy checks and errors still use the same check implementation as single calls. There is no persistent path-result cache or case deduplication. The old 15-second stress gate retains its threshold. Subsecond results are observations on the measured host.

| Checklist phases | Evidence |
|---|---|
| 0–2 | Traced normal suite entry, config admission, runtime imports, file observations, per-case identities, gate aggregation, CLI and Markdown. |
| 3–4 | Timed admission, execution, and the full command separately. Reviewed per-row copying and retained evidence. Peak memory and package size were outside scope. |
| 5–6 | Kept all report and result content. Independently compared the saved bytes to stdout and the receipt digest. No provider calls were needed. |
| 7–9 | Kept per-case probes, skips, path policy, status and failure behavior. Tested parity between quiet serial, quiet parallel and filtered execution. |
| 10–12 | Qualified across supported released runtimes and verified artifact and consumer contracts. |
| 13–16 | Kept the existing gate and CLI. Added a repeatable timing harness and an independent semantic parity control. No dependency changes. |
| 17–18 | Recorded paired timings and qualification outcomes below. |

## Reproducing the measurements

In disposable baseline and candidate checkouts, run the original stress fixture with `kujo test-run tests/stress_tests.kujo -v`. For alternating samples, use the benchmark below. It independently matches every case row, gate, coverage and attempt across revisions, excluding attempt duration. It compares the Markdown report after removing the measured duration. Each CLI observation includes publication.

```sh
python3 tests/qualification/file_scale_benchmark.py --kujo /path/to/kujo \
  --baseline-root /path/to/baseline --candidate-root /path/to/candidate \
  --output /path/to/receipt.json
```

[Benchmark source](../../tests/qualification/file_scale_benchmark.py)

## Measured results

Kujo 1.8.1 ran one warm-up pair and three alternating timed pairs on the same host. Every run preserved 1,000 successful case rows and the same case identity, gate and coverage evidence. The independently normalized report hash matched across all observations.

| Phase | Baseline median | Candidate median |
|---|---:|---:|
| Configuration admission | 3,815 ms | 144 ms |
| Execution and result assembly | 5,643 ms | 322 ms |
| In-process suite total | 9,458 ms | 466 ms |
| CLI wall time, including startup and artifact publication | 17,784 ms | 3,834 ms |

The three candidate suite samples were 440, 479, and 466 ms. The existing 1,000-case workload was 20.3 times as fast by median in these samples. The CLI median improved by a factor of 4.6. The CLI and suite timers have different start and end points. These results describe this repeated single-path workload on the measured host. [Raw measurements](../qualification/release-file-scale-performance.json)

## Qualification

The unchanged native stress test recorded 427 ms for all 1,000 checks. Its separate 900-case repeated-read workload recorded 4,868 ms in serial and 994 ms with eight workers. All 399 native tests and 77 independent controls on each of Kujo 1.8.1 and 1.9.0 passed. Both snapshot storage modes, the local release script, and artifact verification passed. Dispatch accepted all four portable verdicts. Paperclip passed all 18 targeted assertions with its default watchdog on this run.
