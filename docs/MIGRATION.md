# Migration to explicit outcomes

Existing suite configuration remains the entry point. `acceptance` defaults to `standard`. Existing case names become case IDs unless explicit IDs are given. Names and effective IDs must be unique within a suite. Preserve an ID while renaming a case only when it represents the same requirement. Retain prior definitions rather than replacing their historical receipts.

| Earlier assumption | Current consumer behavior |
|---|---|
| Zero failed means success | Consume `gate.verdict` or the process status. Empty, fully skipped, and error-only evaluations cannot pass. |
| Skipped cases may also be marked passed | On legacy reads, skip takes precedence. For new records read `outcome` and use the compatibility booleans only as projections. |
| Product failure and configuration error both exit 1 | `run` uses 1 for failed assertions and 2 for inconclusive, execution or input problems. A failure to start the Kujo runtime can still have a runtime-specific code. |
| `last_run` shows only one trial | Repeats preserve all trials, with a summary and flattened rows keyed by case and trial. |
| `total = passed + failed + skipped` | Use `coverage.planned` and `outcomes`. Old aggregates do not encode blocked, timed-out or unvisited cases. |
| Check timeout or failed preparation is a defect | Observe `outcome`, `lifecycle` and the gate reason. |
| Compare indicates change whenever aggregate totals change | Use eligibility and case-level transitions. A change of population is visible. |
| A pinned v1 adapter admits only process exits 0 and 1 | Keep the existing engine pin until the adapter handles 2 as incomplete and validates `indeterminate` separately. |
| Parallel mixed execution can reorder command and file checks | Suites with potential command or hook effects preserve author order. Independent file-only workloads retain their fast path. |

Archived suites should be validated offline and left in place. The compatibility harness reads original hashes and invokes configuration admission only. Historical outcomes remain historical. Legacy reports can be rendered and compared descriptively, but they do not gain absent identity or coverage by being read through the current CLI. Choose a fresh output directory and emit a new receipt for a new strict gate.
