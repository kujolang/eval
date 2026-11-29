# Eval command evidence hardening

This pass began from clean Eval `main` at `e435ef2b4ba1224d095ac86af8d4ac4bd6105979`. The verified implementation is `336b2364264b58a51e4d3ded02de78cd3e38a2b0`. The review followed the shell result through command checks, stdout checks, lifecycle hooks, the gate, and the portable result. Five independent controls reproduced defects on the starting revision. [Verification receipt](../qualification/release-command-evidence-hardening.json) · [Previous snapshot audit](release-snapshot-hardening.md)

| ID | Priority | Observed defect | Correction and evidence |
|---|---|---|---|
| C1 | P0 | Invocation failures could satisfy a negative check or an exit expectation. Some checks dropped the process status and reported ordinary assertion failure or success. | Classify shell statuses 126 and 127 before scoring. The control uses a non-executable local file and an unavailable program across five assertion types. |
| C2 | P0 | A timing check could pass because a command failed quickly. | Require exit zero before applying the timing threshold. Controls preserve timing observations and support deliberate failures in checks designed to inspect them. |
| C3 | P0 | Stdout truncation could hide a forbidden value or introduce the engine's truncation marker as apparent output. | Reject incomplete stdout before inspecting it. Keep a bounded preview and a typed truncation flag. An actual short command that prints the same marker still matches normally. |
| C4 | P0 | Structured stdout checks could classify interrupted processes as product failures after attempting to interpret incomplete output. | Preserve the runtime's interruption state at the shared process boundary. The control interrupts a disposable subprocess and verifies both a case and a setup hook. |
| C5 | P1 | The command limit was described in bytes and measured in characters. | Count UTF-8 bytes. The control checks a multibyte command on both sides of the existing 32 KiB limit. |

## Compatibility and scope

The existing CLI flags, receipt schemas, artifact paths, runtime pin, and dependencies retain their forms. Ordinary nonzero exits still work with failure, exact status, and stdout assertions. Shell statuses 126 and 127 now reject as evaluator errors. Timing and snapshot assertions require successful completion. Stdout assertions require a complete capture under the existing 10 MiB limit. Eval can classify interruptions that the runtime reports directly. A shell or wrapper may still turn a child signal into a normal positive exit status. [Check reference](../eval-suite-reference.md)

## Checklist coverage

| Phases | Evidence and disposition |
|---|---|
| 0–2 | Traced execution, policies, status and timeout handling, output checks, lifecycle, bounded diagnostics, and portable consumers. Shared typed failure processing between the checks and hooks. |
| 3–4 | Reviewed capture budgets, preview processing, and repeated diagnostic serialization. Measured matched successful command workloads. CPU and peak memory were outside the measurement. |
| 5–6 | Retained machine-readable status and truncation state with a bounded preview. The controls use local deterministic processes with no inference calls. |
| 7–9 | Checked unavailable program statuses, self-interruption of disposable fixtures, preserved hook behavior, redaction, and evaluator failures. Process isolation and command policy enforcement remain supplied by the existing runtime and caller configuration. |
| 10–12 | Exercised the released runtimes, existing native coverage, release shell, artifact verification, and portable consumers. |
| 13–16 | Added regression controls to the in-repo independent harness. Updated check documentation and changelog. Preserved package and provider scope. |
| 17–18 | Implemented and qualified the five corrections above. The receipt records commands, test counts and measurements. |

## Verification

All 72 independent controls passed on each of Kujo 1.8.1 and 1.9.0. The local release script passed after the first candidate attempt hit a host filesystem space error. The artifact contract and snapshot storage in both modes passed. Dispatch accepted all four portable outcomes. Separate process checks confirmed that stderr truncation leaves complete stdout usable and that the JSON path check can still inspect an ordinary nonzero exit.

Native qualification passed 398 of 399 assertions. The 1,000-file stress case missed its 15-second budget on the baseline and candidate in full and isolated runs on the shared host. All other stress assertions passed. Those measurements leave the candidate's timing qualification open. The Paperclip suite's default 5-second test watchdog expired on one of its 18 tests. The same test timed out at the default budget on both revisions when run individually. All 18 assertions passed with a 20-second Vitest watchdog. The diagnostic invocation retained the product assertions and made no repository changes. Both observations are recorded in the receipt.

A 25-command matched workload produced the same ordered case outcomes and stdout values. Across five alternating timed samples per revision, the baseline median was 7,176.1 ms and the candidate median was 7,804.3 ms. Sample ranges overlapped on the busy host. These samples do not resolve the runtime cost of the changes. [Verification receipt](../qualification/release-command-evidence-hardening.json)

## Release boundary

Hosted CI for the starting revision passed. Candidate hosted CI must still qualify timing before release signoff. [Starting revision CI](https://github.com/kujolang/eval/actions/runs/46285641356)
