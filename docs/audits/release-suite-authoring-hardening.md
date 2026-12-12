# Eval suite authoring and watch hardening

Repository `kujolang/eval`, branch `main`. The starting revision was `1641844cd9a3fc7182400ac631a0d27544e72c18`. The implementation is at `2086e941b9743fe3db922c0bd215ef520f8a314a` and the compatibility correction is at `bccf49b58991045f444a6060db2ddfce4ba32563`. Eval uses Kujo for deterministic suite admission, execution, and evidence publication. This pass follows the [earlier CLI evidence audit](release-cli-evidence-hardening.md) into suite creation, graph admission, and watch startup.

## Findings

| ID | Priority | Baseline evidence | Resolution |
|---|---|---|---|
| A1 | P0 | A string `depends_on` was silently replaced by an empty list. The linter, importer, and dry run all accepted it. | Require an array and report the offending case. Preserve the legacy literal `false` empty list covered by file-batch parity. |
| A2 | P0 | The linter and importer accepted an unknown prerequisite or a cycle. The dry run rejected both. | Share the existing seeded-order-compatible graph planner across authoring and execution. Reject the invalid graph before publishing or running cases. |
| A3 | P0 | An import of 1,048,574 bytes produced a 1,048,614-byte suite. Initialization reported success and lint subsequently rejected the output. | Validate the exact serialized suite before atomic publication under the same byte limit as the reader. |
| A4 | P1 | A template selector could use the default cases under an unrecognized name. Existing target files could surface an unstructured runtime error. Import source and template flags silently competed. | Reject ambiguous arguments, report an unknown template or an existing template target, and preserve the user's files. A successful deliberate import still replaces the suite. |
| A5 | P1 | An unchanged malformed starting suite made `watch` exit successfully. `watch --json` produced human text on stdout, including for startup read errors. | Admit the starting definition without running it, preserve its status until recovery, and reserve stdout for line-delimited result objects. Activity messages go to stderr. |

The result and configuration schemas, runtime pin, permissions, and dependencies are unchanged. `depends_on` already required an array in the schema. Standard seeded ordering still changes root priority and preserves prerequisite order. Initialization supports the existing template and import modes. Explicit imports now honor output and snapshot directory options. Template creation retains the runtime's existing no-overwrite behavior, and existing directory placeholders remain intact. Human watch output and idle behavior for valid definitions remain supported.

## Checklist coverage

| Phases | Evidence and disposition |
|---|---|
| 0–2 | Reviewed earlier audits, public CLI and config APIs, normalizations, suite examples, package exports, and dependency traversal. Reused the existing graph algorithm. |
| 3–4 | Preserved execution scheduling and stack bounds. Used a paired 1,000-case lint check to assess the added authoring validation. |
| 5–6 | Separated watch status chatter from machine results. Ordinary run reports, replay, retry evidence, and tool registration are unchanged. |
| 7–9 | Verified malformed graphs, file-size boundaries, atomic writes and refusal to replace a template target, existing placeholders, and watch recovery. Suite commands are not evaluated by authoring admission. |
| 10–12 | Checked published CLI contracts, migration, import boundaries, tool count parity, the dependency-free package setup, and the historical definition corpus offline. |
| 13–16 | Registered behavioral controls in the existing qualification gate. Updated README and migration docs. Kept compatibility helpers and made no cross-repository changes. |
| 17–18 | Applied the fixes and recorded the verification below. |

## Performance and compatibility verification

Two paired passes linted the same 1,000-case suite with Kujo 1.8.1 and compared the full normalized results. They matched. Median wall time was 1.864 s before and 2.134 s after in five measured pairs, then 3.58 s before and 3.47 s after in eight pairs. The second pass measured 0.73 s of median user CPU on both revisions with `/usr/bin/time -lp`. The host was heavily loaded and the wall-time direction varied. These measurements do not establish a general latency change. The changed paths add no dependencies.

`python3 tests/qualification/corpus.py "$HOME/kujo-eval-retrospective" --kujo "$KUJO_1_10" --output "$RECEIPT"` admitted the same 901 of 920 historical rows in both checkouts. The other 19 lacked matching definition bytes. The corpus check executed zero historical evaluation commands.

## Qualification

- `python3 tests/qualification/qualify.py --source-root "$BASE" --kujo "$KUJO_BIN" --only <fixture>` reproduced the four new qualification departures on the starting revision. The matching candidate controls passed for `authoring_rejects_invalid_dependencies`, `init_keeps_admitted_definitions`, `watch_reports_initial_invalid_definition`, and `watch_json_is_an_event_stream`.
- Existing controls for dependency ordering, explicit import errors, watch recovery, and missing watch updates passed on the pinned runtime.
- A seeded dry run and lint agreed on the exact order of a 1,000-case prerequisite chain. The dry run did not publish evaluation artifacts.
- The starting revision passed 133 of 134 fixtures locally on the first attempt. The command-length fixture timed out under load and passed on a targeted rerun. The previous hosted baseline passed on both operating systems. [Baseline CI](https://github.com/kujolang/eval/actions/runs/49018985147)
- The first candidate qualification exposed a compatibility regression for literal `false` dependencies. The follow-up restored the established sentinel and passed the file-batch parity control. The first candidate also had a local interruption-test timeout, which passed on rerun.
- `KUJO_EVAL_CHANGELOG_BASE_REF=1641844cd9a3fc7182400ac631a0d27544e72c18 KUJO_BIN="$KUJO_BIN" bash scripts/release_quality_gates.sh` passed all automated gates in the clean compatibility checkout at `3972dfdda548dc1aed16126115d3b5597fa87e38`. All 138 independent fixtures passed. The receipt SHA-256 is `407453abfac65f87ca61564d94be5e27ce788816b155b26de4ae89601ce08d63`. The same engine and fixtures were rebased over the upstream artifact-guard update. The updated guard passed separately. Human signoff was outside this run. [Hosted run for the rebased code](https://github.com/kujolang/eval/actions/runs/49029679701)
- `kujo test-run tests/<suite>_tests.kujo -v` passed 403 native assertions across the benchmark, CLI integration, contract, control contract, coverage, quality, security, stress, and Watchdog suites after rerunning the two suites with initial failures. The cached-report case also passed an independent before-and-after replay. Kujo 1.10.0 passed the four new qualification fixtures and the file-batch compatibility control.
- Import boundary checks, README count parity, supply-chain checks, and whitespace checks passed.
