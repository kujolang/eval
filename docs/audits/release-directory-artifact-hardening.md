# Eval directory change and artifact inspection hardening

Repository `kujolang/eval`, branch `main`, baseline `61d65924b3cf012e3adb384ae5035d1b97c3c4f0`, implementation `647c614d07d5dc0017d3c93f5ab0e5249dddd7bb`. Eval runs standalone on pinned Kujo 1.10.0 and publishes portable workflow evidence. Earlier passes reviewed directory equality, the shell export case selection, and binary diff. This pass reviewed how callers specify changes and inspect or export artifacts.

| ID | Priority | Finding and baseline evidence | Change | Status |
|---|---|---|---|---|
| D1 | P0 | `export` in `main.kujo` could overwrite its own suite. A synthetic baseline suite was replaced through a relative path alias. | Reject a destination resolving to the suite being read. Keep atomic output replacement for a distinct destination. | Fixed |
| D2 | P0 | `directory_contains` trimmed the expected substring and treated a non-string pattern as an unrestricted count. A filename without the requested spaces passed. | Keep substring bytes and reject a non-string pattern. | Fixed |
| D3 | P1 | Before-and-after directory qualification could only accept identical trees. A separately checked acceptable edit set still failed the existing comparison. | Add exact `expected_changes` groups and report missing and unexpected changes. Share expectation validation between runtime and lint. | Implemented |
| D4 | P2 | `diff --json` and `snapshots --json` emitted prose. A file mismatch and an unreadable observation shared exit 1 in the text interface. | Produce stable envelopes on opt-in JSON. Diff gives unreadable or invalid comparisons exit 2. | Implemented |
| D5 | P1 | The exporter repeatedly concatenated a growing script. | Join the command records once. Preserve generated script bytes. | Fixed |

## Compatibility and trust boundaries

Directory checks still read bounded, caller-selected workspace trees using the existing path policy and binary digest implementation. Expected change paths identify observed entries and do not drive filesystem access. The pass adds no command permission, network access, package dependency, output lock, or retention policy. Shell export writes trusted suite commands as before. The new alias check protects the loaded source from accidental overwrite and does not coordinate concurrent external writers.

The receipt, workflow projection, check inventory, and environment variables retain their existing interfaces. `directory_diff` keeps equality semantics when the optional expectation is omitted. Whitespace in `directory_contains.pattern` now participates in matching. JSON diff distinguishes a known difference from unavailable evidence. Direct CLI text behavior is preserved. No downstream source changes are required. [Migration and compatibility](../MIGRATION.md)

## Export timing

The same 1,000-case offline suite contained 784,035 input bytes and produced a 744,058-byte script. The probe checked the full output against an independent Python construction and verified that all 1,000 raw commands were emitted. It invoked the public CLI using Kujo 1.10.0 on macOS. One warmup per revision preceded three alternating measured pairs.

| Revision | Wall samples | Median |
|---|---|---:|
| Baseline | 3.270 s, 4.296 s, 2.230 s | 3.270 s |
| Implementation | 1.551 s, 1.548 s, 1.715 s | 1.551 s |

That is about 2.1× faster for this fixture. Memory, token count, and other export populations were outside the measurement.

## Checklist coverage

| Phases | Review |
|---|---|
| 0–2 | Read prior CLI, directory, artifact, snapshot, report, and evidence audits. Traced command dispatch, suite admission, read and publication primitives, schema, and direct assertions. |
| 3–4 | Paired bounded export workloads, verified byte equality, and retained directory traversal and binary hash limits. |
| 5–6 | Added compact machine-readable inspection using current command discovery and result envelopes. The pass adds no registration, retry, replay, or inference paths. Large case diagnostics still use the existing bounds. |
| 7–9 | Verified unreadable versus changed files, invalid expected trees, literal paths, and source/output aliases. Existing publication and snapshot ownership rules continue to apply. |
| 10–12 | Updated CLI help and Draft 7 schema. Inspected portable projections and retained local package/runtime pins. Added independent controls for the new behaviors. |
| 13–16 | Registered controls in the existing release suite. Updated the CLI reference and migration guide. Retained historical receipt readers, consumers, and supported text output. |
| 17–18 | Implemented the findings and compared qualification from clean source clones. |

## Verification
- `KUJO_BIN=<1.10.0> bash scripts/release_quality_gates.sh` passed in the untouched baseline clone. The independent additions failed as expected on that baseline. The controls exercise wrong and missing change sets, malformed expectations, literal-space false positives, binary inspection and alias protection.
- `python3 tests/qualification/corpus.py "$HOME/kujo-eval-retrospective" --kujo <1.10.0> --output <receipt>` admitted all 901 checksum-matched suites on both validators. Nineteen rows were unavailable or changed. No historical evaluation commands were executed.
- The Draft 7 schema passed five independent controls. Schema admission was unchanged for 15 repository examples. Additional CLI probes verified JSON diff in both VM and interpreter modes, rejection of case-folded output aliases on this host, and equality semantics for an explicitly empty change set.
- The candidate passed all 162 independent fixtures and all automated local release gates on Kujo 1.10.0. The baseline passed 158/158 with receipt SHA-256 `564982b1c7c821eeec6a5130f92854d20b3e3b456ce049f8a644989ee9a44990`. Candidate receipt SHA-256 `75842d22d5f49d81961f90d2b8672a6637485f865d1e94a8eff7f7e4d0ea4de9`. Both receipts record clean source trees.
- `kujo test-run tests/<suite>_tests.kujo -v` passed all 404 native assertions across nine files. Snapshot storage passed under `kujo run` and `kujo run --interpreter`.
- `git diff --check` and the repository artifact guard passed. Automated benchmark budgets were satisfied. The fresh benchmark history had one of six observations required for the trend gate. Hosted platform checks and human release signoff were outside local qualification.
