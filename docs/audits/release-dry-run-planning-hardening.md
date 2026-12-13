# Eval dry-run planning hardening

Repository `kujolang/eval`, branch `main`, baseline `3a2aa38ed61ea2cb4f8da1083da1f27368f49174`, implementation `53eb13cfdd89079254d260956e00b18cf30cc5d5`. Eval is a standalone evaluation engine on pinned Kujo 1.10.0. This pass followed dry-run requests through the CLI, selection, dependency planning, identity admission, coverage, and output publication. It builds on the earlier acceptance and suite-authoring audits.

| ID | Priority | Finding and baseline evidence | Change | Status |
|---|---|---|---|---|
| DP1 | P1 | The dry-run branch in `src/eval_core.kujo` exposed aggregate names and counts but omitted eligibility reasons, effective paths, and the coverage ceiling. Its baseline control had no output directory or acceptance forecast. | Report eligible, mandatory, and required-group coverage. Add per-case IDs, reasons, and unavailable prerequisites only with verbose JSON. | Implemented |
| DP2 | P0 | The CLI discarded the requested repeat count when rendering plans. Its plan omitted the requested trial count and static barriers to strict acceptance. The strict baseline control had a reused output directory and selected a snapshot update without identity, yet surfaced none of those blockers. | Build a plan directly, preserve requested trials, and surface known blockers. Share strict identity, snapshot update, and output checks with live execution. | Fixed |
| DP3 | P0 | A dry run could point its summary channel at a source suite, reserved run artifact, or nonexistent external directory without reporting that the live run would reject it. | Use the publication path rules in the planner and resolve a prospective output from the nearest existing directory without creating it. | Fixed |

## Compatibility and boundaries

Existing JSON fields and the zero exit for successful plan construction are preserved. Plans add optional detail and descriptive blocker codes. The coverage ceiling assumes every eligible assertion completes. It is a scheduling forecast. Eligibility can change if setup or prerequisites fail at runtime. The identity forecast checks metadata shape and strict requirements. Live execution still verifies the subject and evidence bytes. CLI output conflicts are observations at plan time. The live runner retains its publication lease and checks again.

Dry-run planning executes no hooks or assertions and creates no report or output directory. The ordinary result schema, receipt, workflow projection, guardrails, and acceptance policies retain their established interfaces. The pass adds no tool registrations, dependencies, environment keys, or cross-repository changes. Existing callers that use names and counts can continue to read them. [Assurance reference](../ASSURANCE.md)

## Output and runtime observations

A synthetic 1,000-case suite selected 950 cases. All runs used the same check definitions and selection order. A Python probe verified identical eligible lists, absence of check parameters in the output, and absence of writes from the setup hook or plan publication. Local macOS with Kujo 1.10.0 used one warmup and three alternating measured runs per mode.

| Mode | Stdout bytes | Median wall time |
|---|---:|---:|
| Baseline compact | 15,326 | 0.539 s |
| Candidate compact | 15,779 | 0.578 s |
| Candidate verbose | 126,889 | 0.609 s |

Compact output grew by 453 bytes in this case. Detailed output is opt-in. Timing varies with machine load and suite composition. No throughput or token-count claim is made.

## Checklist coverage

| Phases | Review |
|---|---|
| 0–2 | Traced current CLI, core plan, admission, report rerun, receipt boundaries, case selection, required groups, and dependency order. Removed dry-plan routing through the trial aggregator. |
| 3–4 | Checked the existing input and result bounds and paired plan output size and runtime. Planner coverage counts are independent of verbose row allocation. |
| 5–6 | Kept detailed decisions opt-in. Verified that the plan omits case parameters and uses existing command discovery. No inference, replay, tool-registration, or provider changes. |
| 7–9 | Exercised invalid identities, unavailable prerequisites, impossible trial or coverage goals, alias and reserved-path checks, and no-write execution. Live lifecycle and publication checks retain their role. |
| 10–12 | Reviewed the dry-run envelope, output paths, existing package pin, result consumers, and historical suite admission. Added independent CLI controls. |
| 13–16 | Wired controls into the automated release gate and updated operator and agent docs. Preserved compatibility readers and existing command flags. |
| 17–18 | Implemented the findings and tested clean baseline and candidate clones. |

## Verification
- The previous revision passed its full release script. Two added CLI controls failed on that baseline and passed in the focused follow-up. Nine focused controls passed, including strict exclusions, evidence freshness, minimum trials, earlier dependency and guardrail controls, and cached report behavior.
- Independent probes returned identical JSON for `run` and `report` dry-run invocations under the VM and interpreter. Both left a prospective nested output directory absent.
- `python3 tests/qualification/corpus.py "$HOME/kujo-eval-retrospective" --kujo <1.10.0> --output <receipt>` admitted all 901 checksum-matched definitions in both validators. Nineteen rows were unavailable or changed. Historical commands executed were zero.
- The full `KUJO_BIN=<1.10.0> bash scripts/release_quality_gates.sh` passed on clean baseline and candidate clones. The baseline passed 162/162 independent fixtures with receipt SHA-256 `2271a258f5e88ac1d75de8a64583c5dc282ff177e417a5eb088109a53d5279b7`. The candidate passed 164/164 with receipt SHA-256 `16e493d222fdeac44939f00af289d9a85b05a3ce74cb8c03a00e6e95b58e8468`.
- All 404 native `kujo test-run` assertions passed. Snapshot storage also passed under both runtimes. Artifact guard and `git diff --check` passed. The benchmark budgets passed and trend analysis deferred with one of six observations. Hosted CI and human release signoff remain separate.
