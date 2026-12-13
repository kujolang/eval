# Author evaluations with Eval

1. Name the requirement and observable behavior. Record a stable case ID and reference the Spec requirement where available.
2. Choose an objective oracle whenever one exists. Use a known-good control and a known defect. Add a boundary and an unaffected behavior when consequences warrant it.
3. Select a [pattern](PATTERNS.md). Label syntax, availability and artifact presence as smoke evidence. Check user-visible behavior directly.
4. Freeze the case, dataset and approval inputs before evaluating the candidate. Keep the oracle and holdout custody outside candidate control.
5. Discover the command surface and run `list-checks --json`, `lint` and `run --dry-run --json`. Check coverage and `known_blockers`. Add `--verbose` when you need case selection reasons. [Command inventory](COMMAND_INVENTORY.md)
6. Use `run` in a new output directory. Select the [strict evidence policy](ASSURANCE.md) for release-critical gates. Capture failed, skipped, blocked and inconclusive outcomes.
7. When a fixture or baseline must change, preserve the earlier definition and outcome. Compare before and after against the same corrected oracle when possible.
8. Preserve trial and attempt evidence, keep replay separate from live inference, and report unknown measures as unknown.
9. Verify the receipt and use a separate oracle or consumer for decisions. Use `compare --summary-only` to inspect eligibility, recorded gate verdicts and case change counts. Inspect the full case rows before attributing a case change to the candidate.
10. State exactly what the retained checks establish. A narrow passing oracle supports a narrow claim.

[Result and policy reference](ASSURANCE.md), [external evaluator](EVALUATOR_EXTENSION.md), [migration](MIGRATION.md).
