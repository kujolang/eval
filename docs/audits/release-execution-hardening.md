# Eval execution hardening

## Repository and baseline

This follow-up audits Eval on `main` from clean revision `ddb89bcde89f14cb2586c5203361cec295201e12`. The verified implementation is `26e94d5`. The [previous hardening pass](release-candidate-hardening-2026-11-26.md) focused on publication and artifact integrity. This pass examined scheduling, retry selection, cohort status, and watch recovery. The local release script passed on the starting revision. Four new independent controls failed on that revision. [Verification receipt](../qualification/release-execution-hardening.json)

Eval uses the pinned Kujo 1.8.1 runtime. Its portable result is consumed by Dispatch and Paperclip. This pass changes Eval only.

## Findings

| ID | Priority | Finding | Evidence and correction |
|---|---|---|---|
| E1 | P0 | Forward dependencies could leave a dependent blocked even though its prerequisite passed later. A text seed failed with a runtime type error. | An independent two-case control reproduced the blocked row. Planning now visits prerequisites first and rejects unknown dependencies and cycles before suite hooks. Seed conversion and bounded shuffle arithmetic support repeatable text seeds. Dry run uses the same planned order. |
| E2 | P0 | `--only-failed` could use a different suite's case names or stale projection data. | The retry selection control targets a shared case name and a changed convenience file. The CLI now derives names from saved case outcomes for the matching suite. It checks the saved result against the receipt when present. |
| E3 | P0 | A repeated run could project skipped trials as execution errors and retain only the first trial's evidence-validity flag. | Two skipped trials produced `evaluation_status: error` and two execution errors on the baseline. The candidate reports `blocked` and zero execution errors. A second control changes required evidence during a later trial and verifies that cohort evidence becomes unverified. |
| E4 | P1 | A completed failed evaluation terminated watch mode before a following edit could recover. | The baseline exited 1 while the recovery definition was already on disk. Watch now uses the exact bytes it observed, continues after a completed evaluation failure, and returns its latest outcome at the bounded polling limit. The regression control observes both verdicts in history. |

All findings in the table have regression coverage in `tests/qualification/qualify.py`. Existing qualification checks continue to run the unmodified release thresholds.

## Compatibility and scope

The CLI and v1 file formats retain their existing flags and schemas. Scheduling uses case names. A previously blocked forward reference now executes after its prerequisite. An invalid dependency returns 2 before hooks, and filtering still controls prerequisite selection. The first write of an invalid suite observed by the watcher is reported without launching it. With `--only-failed`, keep the saved run near its receipt or do a fresh run to repopulate both. That flag accepts older saved results with a matching suite name. The portable result keeps blocked, error, and completed status values.

The dependency audit read checksum-matched bytes for 918 out of 920 historical definitions. Eleven suites in that sample declared dependencies. Those eleven had no forward, unresolved, or cyclic references. No historical checks were executed. This is a dependency compatibility inventory.

## Checklist coverage

| Phases | Evidence and decision |
|---|---|
| 0–2 | Reviewed CLI dispatch, error codes, policy and lifecycle handling, outcome aggregation, bound artifact reads, versioned contracts, docs, baseline suite and cross-repository readers. Saved-run admission is shared between reporting and retry selection. |
| 3–4 | Reviewed scheduling complexity, repeat work, watch input reads and case storage. Membership checks now use a map and dependency traversal uses a bounded iterative stack. Compared identical 100-case workloads, including CLI startup and publication. Peak memory was outside the comparison. |
| 5–6 | Reviewed machine-readable results, watch status and agent-facing execution instructions. The project has no direct model token meter or agent schema registry. The portable cohort status continues to distinguish blocked work from execution errors. |
| 7–9 | Checked failure propagation, prerequisite validity, skipped and cancelled cohort fields, saved-run provenance, output locks, polling consistency, and assertion side effects. The checks exercise missing dependencies, cyclic dependencies, cross-suite selection, and recovery. |
| 10–12 | Exercised CLI and portable consumers against the pinned runtime. Package declarations, external command policy and HTTP interfaces remain independently tested. Added positive and negative controls to the independent qualification suite. |
| 13–16 | Existing CI runs the expanded qualification suite. Updated assurance guidance and release notes. The native library surface and compatibility helpers still have consumers or documented use. No verified removal candidate warranted changes. |
| 17–18 | Fixed the four findings and recorded baseline reproduction, candidate verification, performance and integration evidence. |

## Remaining release work

Hosted CI, Docker packaging, signoff and publication remain separate release steps. Paperclip's distributed Eval pin can advance after publication makes the new commit available. The local test environment can run the candidate directly.

## Local verification

- **399 native tests passed** on Kujo 1.8.1, including all six stress tests. The snapshot fixture passed in VM and interpreter modes.
- **45 independent controls passed** on each of Kujo 1.8.1 and 1.9.0. All three deliberate mutations were detected. The release shell and artifact contract passed.
- Dispatch accepted all four tested portable projections. Paperclip passed all 18 targeted tests on an isolated retry with the real candidate enabled. Its first concurrent run hit the existing five-second candidate fixture timeout. Neither the tests nor their timeouts were changed.
- The 100-case independent workload had median local CLI wall times of 4.76 s before and 4.55 s after. The existing 100-case dependency chain had medians of 5.36 s and 5.40 s. Each arm ran three times with other qualification work active. The samples establish the tested behavior and are too variable for a general speed claim.

The [verification receipt](../qualification/release-execution-hardening.json) records command lines, measured samples, exact revisions and reconciliation of counts.
