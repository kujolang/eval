# Unreleased assurance upgrade

- Canonical case outcomes, planned and mandatory coverage, explicit strict acceptance, and distinct process exits for failed assertions and incomplete evaluation.
- Lifecycle failures, stale evidence, interruptions, every requested trial and retry outcomes remain visible.
- Portable SHA-256 receipts with optional independent digest pins. Case-level baseline comparison and guarded replacement preserve mixed regressions and improvements.
- File digests, binary artifact verification, deterministic numeric tolerances and language-independent external evaluator observations.
- Existing v1 workflow projection remains available with added execution status. Installed consumers that assume exits 0 and 1 require the [migration](MIGRATION.md) before changing their Eval pin.
- Independent permanent [qualification](../tests/qualification/qualify.py), authoring [patterns](PATTERNS.md), an executable strict checkout control, and optional ecosystem links.

See [release readiness](RELEASE_READINESS.md) for verification, remaining ecosystem release obligations and performance measurements.
