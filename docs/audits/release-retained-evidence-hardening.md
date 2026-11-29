# Eval retained evidence hardening

## Repository and baseline

This pass began on clean Eval `main` at `b327fdd8539f41ac38c4bdc0424e2ba9f93c7f9d`. The verified code ends at `4d65648d645e2a979132ac0ab5bb39cc5027ab57`. Eval uses the pinned Kujo 1.8.1 runtime. Dispatch and Paperclip consume its portable projection. The [previous execution audit](release-execution-hardening.md) covered scheduling and retry provenance. This pass followed the saved evidence through selection, baseline replacement, and comparison.

The baseline release script passed. Four additional controls reproduced defects on that revision. [Verification receipt](../qualification/release-retained-evidence-hardening.json)

## Findings and fixes

| ID | Priority | Finding | Action and proof |
|---|---|---|---|
| R1 | P0 | Baseline replacement accepted a pre-existing archive under the expected digest name even when its bytes differed. A new archive also reread the old baseline after validating it. | The CLI checks an existing archive digest and rejects the replacement before updating the live baseline. It archives the exact bytes read and validated under the lease. The control verifies both failed replacement preservation and successful reuse of a matching archive. |
| R2 | P0 | The comparison path interpreted unrelated JSON artifacts or malformed case rows as sparse historical runs. Baseline capture checked a definition digest without validating case records. | Shared validation requires case observations or recognizable legacy counts, and checks outcome, identity, trial keys, modern row totals and comparison context. Malformed input returns exit 2. The controls exercise manifests, portable projections, malformed rows and metadata, and valid aggregate-only history. |
| R3 | P1 | Two runs with different random seed strings could be treated as comparable and produce regression flags. The snapshot update flag also went unrecorded in selection metadata. | Execution controls are recorded in the existing selection object. Comparison suppresses regression and improvement conclusions when controls differ while retaining case transitions. A same-seed comparison still detects a real regression. |
| R4 | P0 | Failed-case reruns were selected by display name, even where case IDs were available. Renaming the original case and reusing its prior name could rerun the wrong case. | The CLI maps saved stable IDs to names in the current configuration. Historical rows without IDs can still match by name. The control proves that the renamed failed case reruns while the unrelated case with the old display name stays skipped. |

## Compatibility and security

The public CLI flags, package dependencies, environment keys and v1 schemas retain their existing forms. Canonical saved results gain optional execution-control keys in the selection object. For older saved runs without these keys, differing sets of controls now limit comparisons to descriptive case observations. Baseline syntax and the checksum filename convention continue to work. Replacement requires a valid pre-existing archive or space to write a fresh one. Erroneous commands report a structured result.

Archive verification establishes byte integrity against the supplied digest. A trusted digest is still necessary for provenance. The existing output lease coordinates cooperating writers. External commands, HTTP policy and the evaluation trust model were reviewed for scope. This pass exercises local retained artifact inputs.

## Checklist coverage

| Phases | Evidence and disposition |
|---|---|
| 0–2 | Inspected the CLI, outcome and receipt helpers, versioned schemas, dependency manifest, release workflow, baseline fixtures and both portable consumers. Comparison and baseline capture share one run-index validator. |
| 3–4 | Examined file bounds, archive hashing, one-read replacement and per-case validation. Measured paired comparator timings with startup included. Peak memory and binary size were outside the measurement. |
| 5–6 | Reviewed the saved evidence handoff and machine-readable comparison. Preserved per-case explanations. Eval has no direct model prompt or token meter. |
| 7–9 | Checked structured failure, malformed artifacts, digest reuse, output leases and stable case identity across edits. New controls exercise those boundaries with temporary data. |
| 10–12 | Reviewed public contracts and runtime pin. Added four controls and ran the existing contract, native, independent and downstream checks. |
| 13–16 | The independent controls run under the existing release gate. Updated assurance guidance and changelog. Kept the documented legacy readers and public entry points. |
| 17–18 | Implemented and qualified the four corrections above. Baseline and candidate observations are recorded in the receipt. |

## Release boundary

Hosted CI, Docker packaging, signoff and publication are separate release steps. The shipped Paperclip Eval pin can advance after publication makes the revision reachable.

## Local verification

All 399 native tests passed on Kujo 1.8.1, including the six stress tests. The snapshot storage fixture passed in VM and interpreter modes. All 49 independent controls passed on each of Kujo 1.8.1 and 1.9.0. The release script and artifact contract passed. The independent harness detected all three deliberate mutations, Dispatch accepted all four tested portable projections, and Paperclip passed 18/18 targeted tests. Separate CLI controls passed for snapshot-update comparability and legacy name selection.

Comparing the same 100 aligned cases took a median of 897.5 ms on the baseline and 734.2 ms on the candidate. Each arm ran three interleaved times, including CLI startup, while other qualifications were active. Both revisions emitted the same 100 transitions. These samples describe this workload.

The [verification receipt](../qualification/release-retained-evidence-hardening.json) records commands, results, and raw timing samples.
