# Eval JSON shape hardening

Repository `kujolang/eval`, branch `main`. Baseline `ccf010859ad184bb068ec24f37932bbfe4dab355`. Implementation `aa6326b28b3365f4485321f903a19d5fe7fe1b60`. This pass followed standalone JSON shape assertions from configuration and lint through file, inline, and command observations and retained diagnostics. It extends the [JSON selector audit](release-json-presence-hardening.md) with whole-object checks. Eval uses the pinned Kujo 1.10.0 runtime and existing command observation and redaction machinery.

| ID | Priority | Finding | Verified correction |
|---|---|---|---|
| J1 | P1 | Shape checks only tested presence. Checking multiple stdout property types required separate executions, which could observe different payloads. Before the change, both shape checks ignored the proposed type and closed-object fields. | `required_types` checks presence and type against a single observed object. `allow_extra_keys: false` checks the exact set of allowed keys. The independent fixture covers a file, inline JSON, and stdout. |
| J2 | P1 | Shape options need consistent validation before observing a candidate. The baseline ignored malformed type maps and non-boolean extra-key settings and launched the command. | The two shape checks share option validation with lint. Negative controls check precise diagnostic locations and confirm invalid options cannot launch the checked command. |
| J3 | P1 | A stdout shape assertion that parsed a non-object discarded the command's redaction flag and audit counts on the root mismatch path. | The mismatch uses the same redacted observation metadata as other outcomes. A local command fixture checks retained audit fields and verifies that the raw marker does not appear in the result. |

Both shape checks retain their original required-key behavior. With no constraints, the file/inline check still requires a JSON object and the stdout check still permits any valid JSON value. The file check accepts its existing CSV shorthand. The new options are additive in the suite schema and are reflected in case details when used. Exact-shape checks count the union of presence and type requirements. Missing properties, type mismatches, and extra keys are reported separately in the bounded assertion details. The stdout non-object mismatch now retains existing command evidence and redaction metadata. Exit semantics, gate and receipt formats, environment variables, runtime pin, and downstream projection schemas are unchanged. There are no downstream source changes. [Suite reference](../eval-suite-reference.md#json_matches_shape-and-stdout_json_matches_shape)

## Performance

Compared the same 12 typed properties in a generated JSON report with one warm-up and five elapsed-time samples per arm. Arms rotated in a fixed cycle on the same host. The external producer appended one byte per invocation so an independent counter verified executions. The legacy form used one JSON Pointer case per property. The new form verified the same required property types with one shape case. Each measurement included CLI startup, execution, and artifact publication.

| Mode | Samples (seconds) | Median (seconds) | Producer launches |
|---|---|---:|---:|
| Baseline, separate property checks | 0.9997, 1.1190, 1.1531, 1.1510, 1.2795 | 1.1510 | 12 |
| Candidate, separate property checks | 0.9144, 1.1817, 1.3004, 1.3924, 1.3159 | 1.3004 | 12 |
| Candidate, one typed shape check | 0.4100, 0.4530, 0.4013, 0.5338, 0.5133 | 0.4530 | 1 |

The single-observation form recorded one case verdict with per-property diagnostics. The legacy form recorded 12 independent case verdicts. The legacy timing ranges overlap and the candidate median was higher for that form. Only use the combined check when the properties belong to the same gate requirement. Peak memory and model tokens were outside the measurement.

## Checklist coverage

| Phases | Evidence and disposition |
|---|---|
| 0–2 | Reviewed previous structured observation and selector work, the suite schema and validator, and both shape checks. Consolidated property inspection while preserving legacy evidence fields. |
| 3–4 | Measured equivalent required types with the held producer and counted its actual launches. Existing file read, stdout capture and evidence bounds remain in force. |
| 5–6 | A single check removes repeated invocation and result envelopes for one object contract. Results retain property-level diagnostics. No model calls, schema registration changes, replay, or new context payloads. |
| 7–9 | Exercised malformed options, root-type mismatches, missing properties, extra keys, literal keys, nulls and redacted stdout. The existing observation, sandbox, retry, concurrency and publication boundaries remain in place. |
| 10–12 | Added optional fields to the suite schema and validated file and stdout paths using CLI fixtures and legacy controls. Runtime and package dependencies are unchanged. |
| 13–16 | Added permanent controls to the existing independent release harness. Updated the suite reference and changelog. Retained CSV and parse-only modes. |
| 17–18 | Implemented the findings and ran the verification below. |

## Verification

- `python3 tests/qualification/qualify.py --source-root "$BASE" --kujo "$KUJO_BIN" --only <fixture>` reproduced all three controls on the baseline. Eight focused controls passed on the implementation.
- Independent Draft 7 validation passed ten new positive and negative controls and matched baseline schema admission on all 15 repository suite examples.
- The clean baseline passed local release qualification with 173 of 173 independent fixtures. The candidate's first full run stopped after the host filesystem returned `ENOSPC` during temporary directory creation. Candidate verification was retried on an isolated 256 MiB RAM volume.
- A direct CLI probe returned identical case outcomes, messages, and details under the VM and interpreter. Both exited 1 for the same mixed passing/failing suite.
- `KUJO_BIN="$KUJO_BIN" "$KUJO_BIN" test-run tests/<suite>_tests.kujo -v` passed all 404 native tests. The snapshot storage contracts also passed with `kujo run` under both runtimes.
- `python3 tests/qualification/corpus.py "$HOME/kujo-eval-retrospective" --kujo "$KUJO_BIN" --output "$OUTPUT"` admitted all 901 checksum-matched definitions, matching the corpus's pinned historical admission baseline. Nineteen definitions were unavailable or had changed bytes. Across the recovered definitions, 121 shape cases used neither of the new fields. The scan and admission check did not execute historical evaluations.
- The candidate passed all automated local release gates with 176 of 176 independent fixtures. The clean checkout used `KUJO_EVAL_CHANGELOG_BASE_REF=ccf0108 KUJO_BIN="$KUJO_BIN" bash scripts/release_quality_gates.sh`. Candidate qualification receipt SHA-256 `da6ed65e51bcf0e9167dc6cc09d1c25cebc1c6f0eafec022f6a09aa9c1977f77`. The optional human signoff gate was skipped. The Git artifact guard and whitespace checks passed.
