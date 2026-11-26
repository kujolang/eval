# ADR 0001 · Separate evaluation outcome, coverage and evidence

Accepted for the unreleased assurance upgrade.

Retain the existing Kujo engine and project-specific oracles. Use exclusive case outcomes and a canonical gate calculation. Suite execution preserves the requested plan, case lifecycle and attempts. Reporting and integration project the same data. This closes the skip ambiguity, stops later trial loss and makes evaluator errors visible.

Retain the ecosystem v1 evaluation result as a projection. Introduce a separately versioned receipt beside that contract. The receipt protects the complete canonical result and bound subject/evidence bytes using independently computable hashes. Keeping the portable projection small protects consumers that have bounded input contracts. Hashes attest to byte identity under an independently known digest.

Use raw suite bytes for exact definition identity and stable case IDs with case definition fingerprints for review. Reject ambiguous comparisons rather than infer a favorable interpretation. Multiple compatible measurements and datasets can be collected outside Eval; it exports underlying observations and does not infer statistical significance.

Use the existing command policies and bounded filesystem primitives. Workcell owns process isolation; an allowlist is not a sandbox. Dispatch owns decisions about executing or retrying workflows, Spec owns requirements, RunLedger and Watchdog own accounting/observation, and release workflows decide whether to release. An external evaluator produces a typed observation. Eval checks provenance and shape without implementing that domain's semantics.
