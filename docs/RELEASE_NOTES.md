# Kujo Eval 2.0.0

Eval checks whether a command, service, artifact, agent, or workflow produced the outcome you asked for. Version 2.0 lets release gates distinguish a product failure from an evaluation that could not reach a verdict. Eval runs standalone and requires no model provider for deterministic checks.

## What’s new

- **Explicit outcomes and coverage.** Every case records a single outcome. A strict gate checks mandatory cases and bound evidence. Reports retain lifecycle failures, retries, repeat trials, interruptions, and cases left unvisited.
- **Receipts you can verify independently.** Bind the suite, subject, and evidence with SHA-256. Use `verify-receipt` to check the result and its inputs, and `verify-manifest` to check the published artifact set. An independently obtained digest lets you check the receipt against a known copy.
- **Comparisons that explain what changed.** Compare cases by stable ID, preserve approved baselines, and see when changed definitions, execution context, or incomplete gates limit attribution. Use `compare --summary-only` for verdicts and change counts, or open the full result for individual cases.
- **More ways to check real outputs.** Verify binary files and exact directory changes, select JSON values with JSON Pointer, check required property types and reject extra keys, or validate a report from an external evaluator. File, command, and workflow checks can share the same acceptance policy.
- **More useful output for CI and operators.** Use clean JUnit, TAP, and NDJSON reports, inspect coverage and blockers with a dry run, or review recent retained history without rerunning a suite. The optional Watchdog exporter links saved runs to their trace and can emit only the suite verdict or nonpassing cases.

## Before upgrading

Use **Kujo 1.10.0 or newer**. The release build uses the pinned 1.10.0 runtime.

| `run` exit | Meaning |
|---|---|
| `0` | The evaluation gate passed. |
| `1` | An assertion failed. |
| `2` | The gate is inconclusive, incomplete, or invalid. Check the outcome, lifecycle record, and gate reason. |

Teach downstream adapters to handle exit `2` before changing their Eval pin. In the portable workflow result, it can appear as an `indeterminate` verdict with an execution status of `blocked` or `error`. Open a fresh output directory for a new strict gate, and keep historical reports and baselines with their original evidence.

Start with the [suite reference](eval-suite-reference.md), [migration guide](MIGRATION.md), or [strict release example](ASSURANCE.md). The [changelog](../CHANGELOG.md) lists the complete set of changes.
