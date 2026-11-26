# Eval release candidate hardening

## Repository and baseline

Scope is the Eval repository on `main`, starting at `8acef205bb6bd72f0f774bd26f55ce49ef1998ae` with a clean working tree. The implemented code is at `be0fabb`. Eval executes deterministic and external-oracle cases and publishes canonical results, human reports, and independent evidence receipts. Kujo 1.8.1 is the minimum runtime. Paperclip and Dispatch consume the portable v1 projection.

The baseline release script passed before edits. Separate controls exposed five behaviors the baseline release script missed. Each of those five controls failed against the starting revision and passed after the implementation. [Machine-readable evidence](../qualification/release-candidate-hardening.json)

## Finding ledger

| ID | Priority | Finding and baseline evidence | Correction and status |
|---|---|---|---|
| H1 | P0 | A rerun produced a failed summary and portable verdict beside the previous passing receipt and saved run. | Fresh reporting uses the run publication path. The result, receipt, portable projection and report join on the same run ID. Verified by the complete artifact control. |
| H2 | P0 | Incremental reporting reused bytes that differed from its report. A damaged saved run silently triggered a new execution. | Cache reuse checks both renderer inputs and report bytes. Normal reporting rejects unreadable or mismatched saved runs. Atomic replacement preserves the previous report during publication. Verified by changed-report, mismatched-result and hook-sentinel controls. |
| H3 | P0 | Manifest verification counted malformed entries and could accept an incomplete checksum list. A custom summary channel could overwrite a canonical artifact. | Verification requires one digest per declared path and rejects malformed or duplicate entries. Artifact hashes are streamed. Aliased reserved summary-channel paths are rejected before hooks. Verified by completeness, duplicate, malformed, and preflight controls. |
| H4 | P0 | A receipt verifier could accept a hash-consistent unsupported gate mode. | Check the gate against the stored policy, validate enumerated outcomes and unique case/trial identities, reconcile outcome and coverage totals, and require a complete passing cohort. Verified by the semantic receipt and valid repeat controls. |
| H5 | P1 | The CLI parsed the definition in planning and again for each trial. An edit during one trial changed subsequent execution. The default CLI worker count masked the suite worker setting. | Admit one definition per invocation, share it across trials, and use the suite setting when there is no worker override. Verified with a controlled definition change and file-only worker selection. |
| H6 | P1 | Idle watching consumed most of a CPU core while waiting. Configuration and subject-context reads filled memory before validating claimed bounds. | Sleep between polls and use regular-file reads with an explicit byte limit for selected config, identity, and subject context. See the paired CPU measurements below. |

## Implementation and compatibility

- `main.kujo` shares fresh execution and publication between run and report. A report can render a failed evaluation successfully. Its canonical gate and exit field carry the result. A strict execution requires a fresh directory. A cached report can read a legacy result without a receipt. If a receipt is present, its result digest must agree.
- `src/report.kujo` verifies the output digest before incremental reuse and uses runtime atomic publication for the report and cache. Older cache metadata is rebuilt on the next successful render. The prior-report backup is best-effort.
- `src/common.kujo`, `src/config.kujo` and `src/control_contracts.kujo` use bounded native I/O. Selected JSON paths still support regular-file aliases. Config, identity, subject context and manifest text are bounded at 1 MiB. Report metadata is bounded at 1 MiB. Cached report bodies and saved run bodies are bounded at 8 MiB. Artifact hashing streams up to 128 MiB.
- `src/receipt.kujo` keeps v1 schemas and result status values. The strengthened verifier rejects contradictory envelope, policy, case and coverage data. Optional externally pinned digests still establish byte integrity. Trusted provenance remains the caller's responsibility.
- `src/eval_core.kujo` keeps the path-based library entry point. The CLI now shares a validated definition across a single invocation. A later invocation observes any saved suite edit.

These changes preserve existing flags, environment variable names and supported report formats. Custom summary channels require an existing parent and a filename distinct from canonical outputs. Manifest verification now requires the artifact list produced by Eval and a matching checksum inventory. Agent guidance uses compact summary or saved artifact references when full details are unnecessary.

## Audit coverage

| Checklist phases | Evidence and decision |
|---|---|
| 0–2 | Reviewed the CLI dispatcher, exported suite path, run storage, full reports, schemas, snapshots, package pin, fixtures, examples, upstream merge and downstream consumers. The duplicate fresh-report path was consolidated. |
| 3–4 | Checked file planning, repeat amplification, publish hashing, cache I/O and idle polling. Retained full case/attempt evidence. Measured idle CPU. Whole-process peak memory was not measured. |
| 5–6 | Reviewed machine JSON, summary-only output, the summary channel, report cache and the qualification guidance. Native Eval has no direct model prompt, token accounting or MCP registry in this checkout. Retained portable receipts and separate detailed output. |
| 7–9 | Reviewed result/exit contracts, report errors, lifecycle, output leases, snapshot root, cache state, artifact bounds and path selection. Fixed verified integrity and publication issues. The workspace and admitted suites remain trusted. |
| 10–12 | Reviewed public library/CLI, published schema names, Kujo runtime pin and dependency-free Eval manifest. Added five independent controls and reran published-runtime, regression, and downstream tests. |
| 13–16 | The hosted pipeline runs the independent suite and propagates the new checks. Updated the assurance contract and changelog. Kept legacy readers, schema names and compatibility helpers with operational consumers. No verified removal candidate justified a scope addition. |
| 17–18 | Applied the fixes above, compared controlled baseline and candidate behavior, and reconciled exact test and runtime evidence below. |

## Performance, security and remaining work

Three runs per arm measured child-process CPU and wall time for the same local 600 ms watch workload, using Kujo 1.8.1 and a static suite. Median CPU fell from **721 ms to 117 ms**. Median wall time was 742 ms before and 746 ms after. CPU totals include CLI startup. The candidate also passed the existing 1,000-case and repeated-read stress requirements. The machine-readable receipt retains the individual samples. The workload covers local deterministic checks and elapsed time.

The review covered trusted suite commands, configured HTTP access, bounded selector files, report caching, verified artifact bytes and atomic report replacement. The output directory lease coordinates cooperating writers. Receipts detect inconsistent evidence and can use a digest from a trusted channel. A multi-file bundle is published in stages. A reader should verify the complete receipt and manifest when it needs both.

- **Needs more evidence.** Hosted Linux/macOS jobs, Docker packaging and release signoff were outside local qualification.
- **P2.** CLI result and trial history storage still materialize bounded evidence before publication. A future streaming format would need its own compatibility contract and measurements.
- **Cross-repository.** The Paperclip candidate test uses its adapter and the committed Eval source. Advance the distribution's component pin as part of publishing the reachable Eval revision. Dispatch uses the existing v1 projection.

## Verification receipt

The candidate passed all 399 native tests, both snapshot execution modes, and all 41 independent controls on each of Kujo 1.8.1 and 1.9.0. It detected the three deliberate mutations. The release script and artifact contract passed. The current Dispatch validator accepted all four tested projections. Paperclip passed all 18 targeted tests with the candidate enabled.

Exact command lines, result counts and historical admission evidence are recorded in the [machine-readable evidence](../qualification/release-candidate-hardening.json). The release script and suites that write outputs ran in disposable checkouts or workspaces. Both native validators accepted the same 918 content-matched historical definitions. Two transient definition files remained unavailable. No historical cases were executed.
