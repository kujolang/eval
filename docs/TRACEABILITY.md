# Research to implementation traceability

Primary research lives at `~/kujo-eval-retrospective`. The audit inventory records 920 retained suite versions, 16,961 historical case rows and 419 run-marked outputs across 53 project or storage labels. These populations describe preserved checks. They do not count distinct experiments, requirements or releases. The evidence groups below resolve in the research ledger.

| Research evidence | Baseline source | Independent reproduction or control | Implementation and verification |
|---|---|---|---|
| SRC-EVAL-05/07/10, H-E07/H-E08, A01/A02 | `src/eval_core.kujo` skipped flags and omitted tail. `main.kujo` success from failed count. | `mixed_skip`, `all_skip`, `filtered`, `strict_exclusions`, `missing_group`, `stopped`. | Exclusive states, planned and mandatory coverage, explicit gate and 0/1/2 status in `src/outcome.kujo`. |
| SRC-EVAL-08, H-E03/H-E04 | `src/report.kujo` integer division before multiplication. | `mixed`, `mixed_skip`, `all_fail`, native report contracts. | All surfaces draw on the same gate. Named rates use explicit denominators. |
| SRC-EVAL-05, DQ01, A05 | `src/eval_core.kujo` discarded lifecycle exits and cached pre-hook contents. | `setup`, `teardown`, `freshness`, `lifecycle_prefetch`, `missing_input`. | Structured hooks, fail-closed preflight, verified digests, safe prefetch ordering. |
| SRC-EVAL-07/12, A07 | `main.kujo` selected the first run only. `src/eval_core.kujo` retained only a final attempt. | `repeats`, `retries`, `minimum_trials`, `interrupted_command`, `interrupted_run`, three mutation controls. | Full cohort and per-attempt evidence and an all-trial gate. Signal termination produces an incomplete result when the runtime can report it. |
| SRC-EVAL-04, H-E35/H-E36, A06 | `compare_runs` compared aggregates. | `swapped`, `baseline`, `incompatible_subjects`, `non_kujo_behavior`. | Stable IDs, eligibility, per-case transitions, explicit baseline replacement and hash-addressed prior version. |
| SRC-EVAL-10, SRC-X-06/07, PAP-01, A11–A13 | Portable v1 did not carry all strict evidence identities. | `signed_digest`, `symlink_and_binary`, `independent_release`, real Dispatch projection probe. | Sibling receipt and identity, bounded verification, v1 projection, independent release check. |
| H-E45–H-E55, H-E69–H-E72, A08–A10/A14 | Structural and performance proxies did not establish behavior. | `external_report`, `model_output`, `non_kujo_behavior`. | Typed external-evaluator adapter, numeric tolerances, digest checks and explicit unknown resource fields. Judge rates and controlled experiments stay in upstream harnesses. |
| SRC-X-01–SRC-X-10, PAP-01, A03/A12 | Integration boundaries were present with mixed qualification. | Worktree-local native Dispatch calls and Python release consumer. | Requirement IDs, optional ecosystem links, bounded aggregate/Watchdog projection and a consumer migration guide. |
| A16/A18 and older snapshots | Historical evidence lacks uniform identity and attempts. | Hash-verified validation of 918 of 920 definition rows at both native validators. | Descriptive legacy reads and no backfilled assurance. Hosted analytics and schedulers remain external. |
| Pinned-runtime regression review | Parallel path independently implemented checks and referenced an unavailable glob helper. Per-character line counting amplified cost. | Native stress test, literal/wildcard and serial/parallel checks, before/after timings. | Reused actual check functions. Fast path shares immutable inputs and equivalent assertions. Wildcards and line accounting work through both paths. |

## Phase ledger

- **A** established independent baseline and corrected status, coverage, arithmetic, hooks, retry and repeat behavior.
- **B** added evidence identity, static baseline records, typed CLI projections and runtime verification.
- **C** implemented bounded domain-neutral artifact evaluation and a file-based evaluator contract. Existing trusted harnesses produce the file.
- **D** preserved standalone installation. Verified the real Dispatch reader and an isolated release consumer. Linked companion tools by IDs and documented the Paperclip version-pin boundary.
- **E** added discoverability, policy and migration references, authoring guidance, and executable fixtures.
- **F** qualified released runtimes and the local corpus. Poor scale evidence led to replacing divergent fast-path assertions with shared check implementations and optimizing line counting before final qualification.

[Qualification results and remaining boundaries](RELEASE_READINESS.md).
