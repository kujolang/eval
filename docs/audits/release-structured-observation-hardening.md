# Eval structured observation hardening

Repository `kujolang/eval`, branch `main`. Baseline `075ec1c1f4ca57a7b358988878cf6572147a4e25`. Implementation `27d870dc992a8bd68705cf481ca8c93419e6c0ac`. This pass followed command captures, JSON contracts, environment observations, and pattern translation into retained evidence. It builds on the [oracle and evidence audit](release-oracle-evidence-hardening.md).

| Priority | Area | Baseline evidence | Correction |
|---|---|---|---|
| P0 | Structured stdout | A valid JSON observation containing a protected value was replaced by the redaction marker before JSON parsing. Both structured check types could fail the assertion despite valid product behavior. | Parse the original complete capture only within structured checks. Protect compared values, command and policy text in their evidence when stdout is redacted. Preserve the redaction hit count when requested. |
| P0 | Environment results | Synthetic environment observations appeared in persisted pass or mismatch evidence. | Keep exact evaluation and preserve presence, variable name and outcome. Withhold both environment values from evidence. |
| P1 | JSON admission and classification | A missing JSON file could appear as a product shape mismatch. Missing sources and delimiter-only shape declarations were handled inconsistently. | Emit explicit evaluator and invalid-input outcomes. Share comma-separated shape parsing with lint. Malformed observed JSON remains an assertion failure. |
| P1 | Wildcard conversion | The translator walked the whole string character by character and repeatedly extended the regex. | Escape literal regex characters natively, collapse adjacent stars, then translate wildcard characters. Preserve anchoring, multiline Unicode behavior and literal-substring matching. |

The public command inventory, policy inputs, exit conventions, schemas, and runtime pin remain in use. Text and snapshot command checks retain their established redacted-stdout behavior. Environment result consumers use the outcome and presence field. The JSON path value check identifies withheld values through `values_redacted`. The evidence boundary applies to Eval's result artifacts. Candidate commands and source files remain under the caller's custody.

## Checklist coverage

| Phases | Evidence and disposition |
|---|---|
| 0–2 | Reviewed previous oracle, file, and release audits. Traced capture, redaction, JSON assertions, evidence projection, schemas, and the pinned runtime. Shared structured-command diagnostics across the two callers. |
| 3–4 | Paired the exact file glob workload on both revisions. The translator processes bounded configuration strings in native passes. Full stdout remains subject to the existing capture bound. |
| 5–6 | Kept protected values out of JSON, report, and attempt artifacts. Verified pass and failure statuses through the CLI. Tool registration and replay remain separate from observation handling. |
| 7–9 | Exercised missing files, missing sources, malformed expectations, protected stdout, and environment values. Checked case classification and existing capture failure boundaries. |
| 10–12 | Reviewed existing text, snapshot, and JSON callers. Added independent controls for evidence projection and multilingual glob semantics. The supply-chain inputs and dependency set remain in use. |
| 13–16 | Registered fixtures with qualification and documented consumer migration. Kept existing extension and ecosystem contracts. |
| 17–18 | Implemented corrections and recorded the qualification below. |

## Verification

- The pinned-runtime baseline reproduced the three data and evidence defects. The existing glob behavior was used as the compatibility oracle for the paired timing probe. Regression controls independently verify multiline, Unicode, literal metacharacters, and anchored glob results.
- All 403 `kujo test-run` assertions across nine files passed on Kujo 1.8.1. Seven targeted independent controls also passed on both 1.8.1 and 1.10.0. Those controls cover structured redaction, JSON input classification, environment evidence, glob behavior, numeric JSON, stdout truncation, and the non-Kujo project example.
- `scripts/release_quality_gates.sh` passed on both clean revisions with Kujo 1.8.1. Independent qualification passed 146/146 baseline fixtures and 150/150 candidate fixtures. Baseline receipt SHA-256 `be4b1249bcbfe26e017d49da046d4715bd9446a10a415ff561fea08efcb9c33c`. Candidate receipt SHA-256 `05cf3e54b16b2254e70d9264ee5506b1f7d259f61ccf583344a9cbca95144563`. Both receipts recorded a clean source tree.
- All 10 output fixtures passed under the VM and interpreter. The candidate medium, large and I/O-heavy suite durations were 166 ms, 481 ms and 728 ms within their configured budgets. The fresh clone had one of six benchmark observations required for a trend check. The local gate ran with human release signoff disabled.
- An initial baseline try stopped when the system volume ran out of space. Both revisions were then checked from separate clean clones on the same temporary RAM volume.

## Wildcard timing

Five alternating measured pairs after one warmup per revision on macOS with Kujo 1.8.1. Each pair used the same local `file_matches_glob` fixture, invoking `kujo run main.kujo run suite.json --output-dir out --json`. The file contained `"package[1].(é)|"` repeated once or 800 times, followed by `" ready\nnow"`. The pattern used the same repeated prefix followed by `"*now"`. Case evidence matched across revisions after excluding attempt duration.

| UTF-8 pattern bytes | Baseline median wall and user CPU | Candidate median wall and user CPU |
|---:|---:|---:|
| 20 | 0.84 s / 0.74 s | 0.96 s / 0.83 s |
| 12,804 | 8.89 s / 8.56 s | 0.81 s / 0.71 s |

The long-pattern median wall time fell about 11×. The short-pattern measurement ran alongside qualification and showed no speedup. The timing covers a CLI invocation for this fixture.
