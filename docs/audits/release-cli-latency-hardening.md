# Eval CLI latency hardening

Eval's previous file-scale pass reduced engine latency. This pass measures separate CLI processes, including startup, reporting, and evidence publication. Final measurements compare `86bf85b` with `feefa60`. The final merge preserves the upstream optimization that joins failed Markdown detail output once. The [verification receipt](../qualification/release-cli-latency-hardening.json) includes raw samples and matching evidence digests.

| Priority | Finding | Change |
|---|---|---|
| P1 | Instrumenting the 1,000-case pass found roughly 2.6 seconds in the failure-name scan on Kujo 1.8.1, even with zero failures. | Use the canonical aggregate to avoid walking case rows on zero-failure runs. Extract names in one ordered pass on failing runs. |
| P1 | Lint ran full admission twice after walking every check against a list of supported names. Dry-run planning repeatedly accessed selections through imported helpers. | Share the check index with admission, run admission once, and build an ordered dry-run selection using normalized definitions. |
| P1 | Comparison and receipt verification repeatedly called generic helpers for already-shaped data. Large cached reports similarly spent time on repeated field access and scans. | Reuse the canonical outcome list, read validated fields directly, reuse the summary projection for publication, and gather Markdown failure details during the table pass. |
| P2 | Backup retention used a character loop per output filename. | Use the pinned runtime's native suffix check. The retention ceiling and deletion order stay the same. |

## Method

Run the benchmark against two checkouts using the same runtime binary:

```sh
python3 tests/qualification/cli_latency_benchmark.py \
  --kujo /path/to/kujo \
  --baseline-root /path/to/baseline \
  --candidate-root /path/to/candidate \
  --output /path/to/latency.json
```

Tests run on an Intel Mac. Each command gets a warm-up pair and three measured pairs with alternating baseline and candidate order. The 1,000-case suite executes distinct case IDs that all check `kennel.toml`. Full scale runs enable SHA-256 artifact checksums and publish to a fresh output directory. Cached reporting starts with a primed incremental cache and verifies retained artifacts. Comparison reads distinct files containing the same result. Independent qualification also exercises opposite outcomes with equal totals, changed definitions, and incompatible subjects.

The external benchmark compares CLI outputs, case rows, attempts, gate, coverage, and Markdown bytes except measured duration. It computes SHA-256 independently and checks each checksummed manifest entry. The benchmark checks performance on this workload without imposing a cross-host one-second CI gate.

## Results

| Command | Kujo 1.8.1 baseline → candidate | Kujo 1.9.0 baseline → candidate | Kujo 1.10.0 baseline → candidate |
|---|---:|---:|---:|
| Version | 154.4 → 155.1 ms | 147.0 → 146.6 ms | 137.5 → 143.4 ms |
| List checks | 158.1 → 154.9 ms | 145.3 → 148.2 ms | 149.7 → 145.3 ms |
| Lint, 1 case | 236.6 → 202.1 ms | 219.1 → 187.2 ms | 161.8 → 160.2 ms |
| Lint, 1,000 cases | 2,433.2 → 390.5 ms | 2,283.2 → 358.3 ms | 660.5 → 363.5 ms |
| Dry run, 1,000 cases | 4,367.8 → 518.1 ms | 3,748.2 → 386.7 ms | 660.9 → 365.0 ms |
| Run, 1 case | 585.5 → 525.0 ms | 314.7 → 291.5 ms | 203.4 → 200.1 ms |
| Run and publish, 1,000 cases | 4,306.1 → 1,448.0 ms | 931.6 → 879.0 ms | 866.8 → 812.0 ms |
| Incremental report, 1,000 cases | 1,967.4 → 1,043.5 ms | 882.9 → 505.1 ms | 438.4 → 401.5 ms |
| Compare, 1,000 cases | 4,444.9 → 884.6 ms | 3,744.6 → 358.5 ms | 698.2 → 360.1 ms |
| Verify receipt, 1,000 cases | 1,880.5 → 292.0 ms | 1,769.3 → 258.2 ms | 412.6 → 254.7 ms |
| Verify manifest, 1,000 cases | 240.8 → 240.0 ms | 166.5 → 165.7 ms | 154.0 → 154.8 ms |

- **Kujo 1.8.1** completed 27 of 33 timed candidate invocations under one second. The checksummed run median was 1,448.0 ms and the cached-report median was 1,043.5 ms.
- **Kujo 1.9.0** completed 33 of 33 timed candidate invocations under one second. The checksummed run median was 879.0 ms and the cached-report median was 505.1 ms.
- **Kujo 1.10.0** completed 33 of 33 timed candidate invocations under one second. The checksummed run median was 812.0 ms and the cached-report median was 401.5 ms.

The pinned release runtime is 1.8.1. Startup-only commands and manifest verification moved within sample variation. The baseline and candidate matched the same independently calculated canonical evidence and normalized Markdown digests across all three runtimes.

A separate Markdown renderer probe compared 1,607 mixed case rows on Kujo 1.10.0. All output bytes matched, including the 804 independently expected failed and error detail sections. Median wall time was 502.1 → 466.5 ms. This probe measures the renderer with startup and fixture loading, separate from full CLI publication.

## Verification

The pinned local release workflow passed. The independent qualification suite passed 77 of 77 controls on each of the three runtimes. Kujo 1.8.1 passed 399 native assertions across 9 suites, both snapshot storage modes, and artifact verification. Dispatch consumed all four projections and Paperclip passed 18 targeted tests. The initial standalone CLI test invocation returned child exit 127 without an explicit KUJO_BIN. The following contract invocation inherited a same-content fixture left by the aborted CLI test. Both suites passed after isolated reruns with the pinned runtime. The local workflow used its default signoff policy. Hosted workflow status is separate from local verification.

## Scope

| Hardening phases | Scope and evidence |
|---|---|
| 0–4 | Establish the baseline, profile CLI admission and publication, reduce repeated work, and measure end-to-end wall time. Peak memory and installation size were outside scope. |
| 5–9 | Preserve full output, publication leases, digest verification, exit semantics, and deterministic selection. Performance gains come from in-process work reduction. |
| 10–16 | Keep schemas, supported runtimes, public commands, and version pins. Verify contracts and consumer behavior. This pass adds no network dependencies, agent output format changes, or new CI timing threshold. |
| 17–18 | Implement the changes, compare two revisions on three runtimes, and execute independent and native verification. |

These timings apply to the listed offline workloads. Child processes, network calls, deliberate waits, and larger or different suites can take longer.
