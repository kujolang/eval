# Eval release blocker resolution

The prior candidate missed the 15-second budget for 1,000 file existence checks, its repeated-read parallel path was slower than serial, and Paperclip rejected an observed native exit 2. This qualification compares the same stress assertions and runs the actual Paperclip adapter against the existing bundle and the new engine. The timing thresholds are unchanged.

## Eval performance

The file-only path was repeating definition normalization, applying mixed-suite scheduling before fast-path eligibility was known, and parsing successful file diagnostics as text-based process errors. The engine now uses admitted definitions, allocates one case row per case in author order, and schedules mixed work only when the file path is ineligible. Successful file diagnostics can contain command-like text without changing the verdict. The independent parity fixture also checks that the engine reads the file even when a suite supplies its own cache value.

| Existing stress criterion | Previous candidate | Qualified candidate on Kujo 1.8.1 |
|---|---:|---:|
| 1,000 file existence checks, limit 15,000 ms | 26,572 ms | 10,371 ms |
| 900 repeated file reads, serial | 22,179 ms | 11,885 ms |
| 900 repeated file reads, eight workers | 27,905 ms | 6,225 ms |

Kujo 1.9.0 also passed all six stress assertions. Its 1,000-case run took 10,608 ms, and the repeated-file run took 11,346 ms serially and 6,512 ms at eight workers.

The 100-check matched benchmark includes CLI startup and result publication. Across three interleaved trials per arm, the candidate median was 1,975.3 ms against 2,687.9 ms for the pinned pre-upgrade engine at one worker, and 2,735.6 ms against 3,467.3 ms at four workers. These are local measurements of repeated-file workloads. [Raw release-blocker evidence](qualification/blockers-cleared.json)

## Regression qualification

On the pinned Kujo 1.8.1 runtime, 399/399 native tests passed. The standalone snapshot fixture ran in both VM and interpreter modes. The independent suite passed 36/36 controls on each of Kujo 1.8.1 and 1.9.0 and caught all three deliberately injected regressions. Dispatch accepted all four real v1 projections. The local release script exited 0 and verified both artifact checksums and the assurance receipt. Separate wrapper controls rejected a producer that emitted passing artifacts and then exited 2, and a successful producer whose summary bytes changed after publication.

Historical admission matched the pinned baseline on all 918 recoverable definitions. Two transient files remained unavailable out of 920 inventory rows. The checks used the preserved definition bytes, without executing historical cases.

The hosted workflow now includes the stress assertions on Linux and invokes the snapshot fixture through both execution modes. It covers the upstream snapshot changes merged during the follow-up.

## Paperclip compatibility

Paperclip now requires a bound `indeterminate` result with `blocked` or `error` evaluation status for exit 2. It uses that result to mark acceptance incomplete, even if some product assertions failed before the evaluator error. Legacy bundled results still use exits 0 and 1. The adapter rejects missing or contradictory evidence and continues to check subject, definition, component and runtime identities.

The Paperclip qualification covers actual candidate pass, product failure, blocked, evaluator error, and evaluator error with a coexisting product failure. It also tests exit/result disagreement and host timeout rejection. A disposable bundle built from the candidate passed the component inventory and checksum verification for all 19 components. The checked-in distribution retains the existing pin until the new Eval revision is published and reachable.

Paperclip's full `npm run verify` exited 0. All 49 test files passed, with 353 tests passed and two non-POSIX controls skipped on macOS. Its checks also verified the local npm tarball.

## Release boundary

The local evidence covers the engine and downstream verdict contract. Hosted CI, an official Docker build, release signing, and package publication are separate release steps.
