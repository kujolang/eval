# Eval portable assertions and outcome hardening

Repository `kujolang/eval`, branch `main`. Starting revision `4aad91764569bde1677c6edf7e9fbb8f05f6ea75`. Assertion implementation `7b6760b6bcadf14712877340c16858ce4c8aa592`. Command policy implementation `80dd2135a6be717bc09abc064eaf605e73360234`. Eval checks published artifacts and software behavior through the Kujo runtime. This pass follows earlier work on structured command observations into JSON addressing, retained comparison diagnostics and file assertions. [Structured observation audit](release-structured-observation-hardening.md)

## Findings

| ID | Priority | Area | Evidence | Correction | Status |
|---|---|---|---|---|---|
| V1 | P0 | Outcome integrity | Five ordinary mismatches produced three timeouts and two evaluator errors. The fallback classifier matched fragments in observed JSON values, required keys, paths and glob patterns. | Classify outcomes where the check decides the result. Keep the legacy reader for historical rows. | Fixed |
| V2 | P0 | Input classification | Missing required paths in selected file checks counted as product failures. Lint missed those omissions, blank JSON sources and blank shape-check commands. | Give the runner explicit invalid outcomes and the linter actionable diagnostics. | Fixed |
| V3 | P1 | Portable locators | Dotted paths cannot express every JSON key or address the root. The baseline rejected all 17 controls using JSON Pointer across file, inline and command input. | Support RFC 6901 string selectors and reuse the existing typed equality and tolerance oracle. Preserve existing dotted paths. | Implemented |
| V4 | P1 | Evidence minimization | The baseline published compared values even when a caller requested the new privacy option. File and inline values previously had no check-level projection control. | Add explicit boolean `redact_values`. Keep verdict and locator while withholding compared values. For command evidence, also withhold command and policy diagnostics and capture error text. | Implemented |
| V5 | P1 | Command policy performance | The initial baseline timed out on the command-length control. The normalizer extracted one Unicode character at a time and repeatedly concatenated segments, including when only built-in safety rules were active. A targeted rerun passed. | Use native token extraction and joining. Preserve existing case normalization and ASCII separator semantics. | Fixed |
| V6 | P0 | Custom redaction policy | A valid custom pattern withheld a synthetic CLI marker. Malformed syntax left the marker in retained output and produced no regex policy diagnostic. The pinned native matcher returns the same false value for compilation failure and an ordinary nonmatch. | Requires a runtime API that distinguishes malformed patterns. Reject invalid redaction definitions before commands execute once that API is available. | Resolved in the follow-up below |

## Design and compatibility

- The existing checks, CLI commands and supported dotted locator syntax remain available. A JSON comparison chooses exactly one locator. New pointer results include `json_pointer` where legacy results include `json_path`. The Draft 7 schema describes both and rejects conflicting selectors.
- JSON Pointer resolves exact object keys and array offsets; the empty string selects the entire document. The runtime parser resolves duplicate object names before Eval can inspect them. Use unique object keys for interoperable fixtures.
- Explicit failure states stop product data from controlling classification. The legacy status fallback still supports old receipts. Missing or invalid definitions can now exit 2 where a mismatched observation exits 1. The affected file checks and exit-code changes are documented. [Migration guide](../MIGRATION.md)
- Redaction is an evidence projection. A suite author or operator still controls and protects the suite definition, selector, case label and original input. This pass adds no network or execution permissions, dependency, environment setting, tool registration, or ecosystem requirement.

## Checklist coverage

| Phase | Coverage |
|---|---|
| 0 | Traced CLI, library, lint, schema, persisted outcome and pinned regex/JSON runtime contracts. |
| 1 | Ran the prior release-quality script from a clean clone and exercised synthetic before-and-after controls. |
| 2 | Unified the equality dispatch for file and stdout observations while retaining source-specific diagnostics. |
| 3–4 | Kept existing capture and file-read bounds and one JSON parse per observation. Checked the existing workload budgets and compared matched command-policy runs. |
| 5–6 | Kept the existing command and schema discovery surface and concise output channels. A comparison can omit copied JSON values while retaining its typed outcome. No model was invoked. |
| 7–9 | Checked admission before a command starts, failed and missing observations, diagnostic-shaped values, and file-existence fast-path parity. This pass adds no state stores, concurrent writes, or retry/replay paths. |
| 10–12 | Compared API and schema behavior, verified the existing runtime pin and native tests, and extended independent qualification. |
| 13–16 | Covered regressions through the existing qualification gate, verified the new reference example, and left existing workflows and compatibility shims in place. |
| 17–18 | Implemented and qualified the changes recorded here. |

## Security and cross-repository follow-up

Before the follow-up, the regex issue depended on `kujolang/kujo` at runtime pin `357796a1a868f2c80bc8f7b8edcc7d6aff384f04`, `src/builtins.rs` function `regex_match`. Its syntax and compilation result must come from the same engine used for matching. A valid nonmatching pattern must continue to be admissible. A malformed redaction rule should produce an invalid policy outcome before execution. The original finding was recorded in SignalBox as `sig_0657cdd8-cc75-40a4-b656-84617508774f`. For comparisons that can retain sensitive values, explicit `redact_values` protects the comparison evidence independently of pattern detection.

## Verification

- Ran `KUJO_BIN=<1.8.1> bash scripts/release_quality_gates.sh` in a clean baseline clone. Its 150-case qualification had one timeout in `command_length_limit_bytes`, before later gates ran. The isolated rerun with `python3 tests/qualification/qualify.py --kujo <1.8.1> --only command_length_limit_bytes` passed. The baseline receipt retains the timeout. Its SHA-256 is `4d9e58c4072c203caa3a06b90405480d44b6355e40d1781172210dead5e60f70`. The interim assertion commit passed 155/155 controls, then its release runner hit a workstation disk-space error while writing a benchmark artifact. The final clean engine completed the full local automated release script with exit 0. Human release signoff was skipped by the default configuration.
- The final clean engine passed 156/156 independent fixtures on Kujo 1.8.1. Qualification receipt SHA-256 `0109d846b19237fa049dce9bbc3a7dcd0f8240293c93efc04c806906d91964f9`. Measured gate-suite durations were 431 ms medium, 1,059 ms large and 1,387 ms I/O-heavy within existing budgets. The trend gate deferred slope checks with one of six required observations.
- The five assertion controls reproduced the baseline shortcomings. The command policy whitespace control passed on both revisions. A differential check compared 360 allow/deny decisions and their reasons using whitespace, Unicode, and both token and substring policies. Every record agreed.
- All 403 native `kujo test-run tests/<suite>_tests.kujo -v` assertions passed against the final engine across nine files with Kujo 1.8.1. Snapshot storage also passed through `kujo run` and `kujo run --interpreter`. The native stress suite observed 903 ms for its 1,000 file existence cases. This was one observed stress run.
- The pinned runtime's three additional redacted command controls retained the correct outcomes for a nonzero exit, malformed stdout, and a missing executable without retaining the protected command diagnostics. Seven targeted assertion controls and a separate pair of command-boundary controls passed on Kujo 1.10.0.
- Independently checked the Draft 7 schema with Python jsonschema, rejected five malformed definitions, and found unchanged admission across 15 repository examples. Extracted and ran the new reference example with Kujo 1.10.0.
- Ran `python3 tests/qualification/corpus.py "$HOME/kujo-eval-retrospective" --kujo <1.10.0> --output <receipt>`. Both validators admitted all 901 checksum-matched definitions. Nineteen rows were unavailable or changed. Historical commands executed were zero.
- The standalone docs parity script passed at `5e7ff28`. The artifact guard compared the upgrade commits against `4aad917`.
- Reviewed Spec's evaluation export and Dispatch's `kujo.evaluation-result/v1` use. The standalone command inventory and shared release handoff need no downstream edits.

## Paired command normalization timing

Kujo 1.8.1 on macOS x86_64, baseline `4aad917` and final engine `80dd213`. Each sample invoked a fresh CLI with one `command_succeeds` case running shell `true` with one quoted argument of repeated `é` characters. Three alternating pairs followed one warmup per revision. The full case result agreed after excluding attempt duration.

| Configured command bytes | Baseline median wall / user CPU | Final median wall / user CPU |
|---:|---:|---:|
| 263 | 1.277 s / 1.079 s | 1.290 s / 1.084 s |
| 8,199 | 3.344 s / 2.403 s | 2.639 s / 1.146 s |
| 32,767 | 16.097 s / 14.370 s | 1.315 s / 1.114 s |

The near-limit command was about 12.2× faster end to end on this workload. The shortest sample showed no improvement. Other host work was active throughout the paired run.

## Follow-up on custom redaction policy

Eval commit `f324c8028ee26a70b1e53c33595b7d444233081b` uses Kujo's existing `regex_count` on an empty subject to validate regex compilation. This uses the matcher’s own syntax and distinguishes a valid nonmatch from a compile error. Eval rejects invalid suite rules, stage overlays, and case rules before launching hooks or checks. Direct command APIs enforce the same boundary and withhold command diagnostics when the redaction policy is invalid. Malformed file regexes produce `invalid_input`.

The release pin and minimum runtime are now Kujo 1.10.0. Git dereferenced the official release tag to `5d1eeca402f0dfbd1450452f796417fad0c5aa00`. The local macOS x86_64 binary used for qualification matched the checksummed release asset byte for byte. [Kujo 1.10.0](https://github.com/kujolang/kujo/releases/tag/v1.10.0)

- Independent before-and-after controls exercised malformed patterns at all configured levels, setup and command non-execution, diagnostics without pattern text, valid matches and valid nonmatches. A second control distinguished malformed file regexes from valid nonmatches. Both controls reproduced the earlier defect on `5739b7b` and passed on the follow-up.
- All 404 native assertions passed on Kujo 1.10.0, including direct API preflight and diagnostics. Snapshot storage, dry-run rejection, and policy explanation rejection were verified in both VM and interpreter modes.
- Historical admission agreed on all 901 checksum-matched suite definitions with zero historical command executions. Nineteen inventory rows were unavailable or changed. The schema admitted a valid suite and rejected invalid redaction values at the suite, stage, and case levels.
- The full local release script passed on clean baseline and follow-up clones using the official Kujo 1.10.0 binary. Independent qualification was 156/156 on the baseline suite and 158/158 on the expanded follow-up suite. The follow-up receipt SHA-256 is `1b52f76380d2850817b689e1fee00a73d89da2d378a6aedd08287cd79dcaa430`. The release script ran with human signoff disabled.
