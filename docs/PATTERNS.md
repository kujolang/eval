# Evaluation patterns

Start with [the simple release smoke suite](../examples/release_gate_suite.json). For a paired behavior change and independent release consumer, run [the strict checkout example](../examples/assurance/README.md). Use a small positive control and a realistic negative before testing the candidate. Keep independent expected values and fixture preparation in runner-owned storage.

See the [19 concrete suite definitions](../examples/patterns/README.md). All fragments are case objects in the [suite schema](../schema/eval-suite.schema.json). The inputs named in fragments are the recorded outputs of your underlying test harness. Use `external_result` with the [extension contract](EVALUATOR_EXTENSION.md) when you need to preserve a verdict rather than a scalar value.

```json
{"name":"tested state","id":"record.applied","check":"json_value_equals","requirements":["APP-04"],"params":{"path":"state.json","json_path":"updated","expected":true,"expected_type":"bool"}}
```

```json
{"name":"clock tolerance","check":"json_value_equals","params":{"path":"measurement.json","json_path":"elapsed_ms","expected":100,"tolerance":5}}
```

| Pattern and when to use it | Positive and negative controls | Evidence and applicable policy |
|---|---|---|
| Bug fix with exact reproduction | Repaired candidate and an unchanged baseline with the known defect | Compare same stable case ID, outcome and oracle digest. Keep setup failure separate from reproduction. |
| Paired regression | Known-bad candidate and passing fixed candidate, each with unaffected controls | [Checkout example](../examples/assurance/README.md). Compare fixed cases by identity. Use strict mode where the gate matters. |
| Feature implementation | Valid invocation and boundary or unsupported input | Require behavioral output observed via `command_stdout_json_path_equals` or the external oracle. One happy path is insufficient for broad coverage. |
| Refactoring | Behavior-preserving implementation and known semantic mutation | Compare outputs or effects across inputs, while excluding stable non-semantic metadata. Track separate semantic and performance checks. |
| CLI contract | Valid argument and invalid option | Assert exact exit/status and typed textual or JSON output. A missing executable remains an execution fault. |
| API behavior | Expected status/body and invalid request | Use `http_status` for transport, plus an external harness for request/response schema, header and idempotency evidence. Pin endpoints and prepared fixtures. |
| Browser interaction | Correct interaction after one click, and a broken or untouched control | Bind an independent Lens or browser result; require direct interaction and avoid inferring usability from HTTP availability. |
| Database state change | Expected new transaction state and roll-back case | Export transaction state with an external query/assertion harness. An absence check over an unreadable database dump is incomplete. |
| Build verification | Intended build target and known invalid input | Require native build exit and a strict artifact digest or manifest; warm caches need explicit provenance. |
| Deployment verification | Correct candidate release and wrong revision | Test observed deployed behavior with controlled integration probes. Require candidate/environment identity when the probe influences a decision. |
| Configuration validation | Valid config and invalid scope/types | Use admission and independent behavior controls. The absence of a configuration error alone is limited evidence. |
| Agent task completion | Correctly completed observable effect and persuasive text with no effect | Check actual artifacts and external effects. Keep parseability and semantic behavior in distinct cases. |
| Tool permission compliance | Authorized operation and denied operation | Verify authoritative permission records or a trusted external evaluator, including unauthorized effects. Candidate-provided self-reports are insufficient. |
| Workflow acceptance | Completed predecessor and blocked/failed predecessor | Check step and artifact states through a portable projection. Include expected blocking behavior and test recovery separately. |
| Local model repair | Known-good code and plausible incorrect patch | Pin task/dataset, keep evaluator independent, and separate localization, admission, compile, behavior and holdout results. Replaying output does not run inference. |
| Frontier model evaluation | Frozen tasks and matched known-good/bad oracles | Bound inference externally and preserve provider/model/seed scope and evaluator judgment type. Analyze costs only when recorded and comparable. |
| Generated documents | Correct extracted content/layout and malformed, incomplete or misleading document | Use a trusted extractor or renderer for structural/visual checks. Bind exact delivered bytes or a trusted manifest. |
| Generated media | Expected duration, format and known malformed media | Bind the file or manifest, and use a media inspector to measure duration, encoding or playback contract. Subjective judgments remain labeled. |
| Release qualification | Strict valid control, incomplete case selection, and tampered artifact | Use a fresh output directory, exact subject oracle and environment, verified receipt digest, and independent consumer. Skip a required case in a negative control. |

For property, mutation, metamorphic and differential tests, generate inputs and ground truth in the project harness, then encode each independently meaningful result as a case or a bound external observation. For holdouts, keep oracle and validation fixtures outside the candidate's execution boundary. A differently named file in the shared workspace is insufficient. For model comparisons freeze cohorts before observing results and export per-trial rows for external statistics.

A case receipt can say `outcome=failed` and `gate.verdict=fail`. A blocked browser fixture can instead say `outcome=blocked` and `gate.verdict=inconclusive`. Check the actual artifacts with `verify-receipt` and run a direct oracle or [the Python consumer](../tests/qualification/verify_release.py) when the verdict affects a release.
