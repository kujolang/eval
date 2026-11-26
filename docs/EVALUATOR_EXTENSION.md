# External evaluators

`external_result` reads a workspace-relative JSON observation written by a separately controlled evaluator. It needs `path`, `evaluator_id`, `evaluator_version`, and `input_sha256`. The [v1 schema](../schema/external-evaluator.schema.json) is language-independent. Use a trusted process, shell script, test runner, browser harness, HTTP client or human review system to produce the file. Eval neither installs an evaluator nor contacts a model provider.

The artifact is bounded to 1 MiB of UTF-8. The check validates the schema marker, verdict, evaluator identity, subject binding, and allowed measurement fields. A wrong identity or malformed payload is invalid input. Missing evidence is an execution fault. A valid failed observation is a product assertion failure within its declared oracle. Capture the underlying direct observations and failing controls outside the candidate's custody.

For model or human judgment, declare `oracle_kind` and `allow_judgment: true` on the case. The evaluator must identify the rubric digest. A model judge must identify provider and model. Subjective judgments can be included as informational cases in strict mode. They cannot satisfy a strict mandatory or optional check. Keep the judge input, versioned instructions, raw response, uncertainty, disagreements and human disposition in the protected upstream artifact bundle, and bind the bundle or its manifest digest. A judgment label or score is never synthesized for an absent dimension.

Amounts use wall/CPU milliseconds, peak resident bytes, token counts and USD micros. Missing measurements are null. These numbers are labeled evaluator-reported. They do not become observed engine metrics or costs merely because Eval verified their format. Use RunLedger or Watchdog to join independently obtained accounting.

A strict external assertion additionally requires the report in the identity's immutable or fresh evidence list and binds its input digest to the evaluated subject. Isolate production of the claim from the workspace under evaluation. A syntactically valid report cannot establish that the oracle was controlled correctly.
