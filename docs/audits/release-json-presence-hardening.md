# Eval JSON presence and literal selector hardening

Repository `kujolang/eval`, branch `main`. Baseline `a5cb4b0da3e2bc0e80178409d358ab6018adc79c`. Implementation `5a21f3cf409b07a332e93282813a47eb041f6caf`. This pass reviewed JSON file, inline, and command observations on pinned Kujo 1.10.0. It follows the earlier portable assertion and redaction work.

| Finding | Priority | Baseline evidence | Implemented correction |
|---|---|---|---|
| Dotted selection could accept a value from the wrong key | P0 | The baseline trimmed each segment after parsing. The control with both padded and unpadded keys failed to select the padded key and could accept the unpadded neighbor. | Preserve interior key bytes and retain trimming around the complete selector. |
| JSON assertions could not verify absence or the existence of a null value without an equality expectation | P1 | The baseline treated all presence-only controls as definitions missing an expectation. It ignored the new presence field when combined with a legacy expectation. | Add explicit `expected_present` with shared runtime and lint validation. Permit a type-only assertion when presence is required. |
| Dotted selector parsing did repeated slicing and concatenation | P1 | The long-selector CLI timing probe exercised a long multibyte object key. Baseline and candidate observed the same value. | Tokenize the already validated grammar in a native regex pass. |

## Semantics and boundaries

The existing JSON check names, result envelope, policy gates, runtime pin, and receipt format retain their contracts. `expected_present` is optional and mutually exclusive with `expected` and `tolerance`. For an absence assertion, the locator must reach the parent and establish a missing final property or supported array index. Bad traversal and malformed JSON still fail. Explicit null and false count as present. Presence checks report the observed presence and never render compared values. Command checks still support `redact_values` for hiding producer diagnostics.

File read limits, shell admission, structured stdout bounds, and stage policy are unchanged by the selector work. The suite schema constrains the new fields. The change introduces no network access, dependency, environment key, or new tool registration. Existing dotted selectors with spaces inside a segment now select that literal key. Use JSON Pointer when edge whitespace belongs to the key. [Migration guide](../MIGRATION.md)

## CLI timing

Both versions read the same file-backed JSON and selected a nested multibyte key with a bracket index. The benchmark used one warmup followed by three alternating measured runs per revision on macOS with Kujo 1.10.0. The retained case and attempt evidence matched after removing attempt timing. Values include process startup and artifact publication.

| Selector bytes | Baseline samples (s) | Candidate samples (s) | Baseline median (s) | Candidate median (s) |
|---:|---|---|---:|---:|
| 56 | 0.860, 1.179, 1.250 | 1.009, 1.270, 1.400 | 1.179 | 1.270 |
| 24,584 | 3.054, 3.015, 2.904 | 1.689, 1.843, 2.156 | 3.015 | 1.843 |

The long-selector median fell 39% for this fixture. The short-selector samples overlap and the candidate median was higher. Memory and token use were outside the measurement.

## Checklist coverage

| Phases | Review |
|---|---|
| 0–2 | Reviewed prior structured checks and portable assertion work. Traced suite admission, validation, JSON observation, selection, and evidence rendering. |
| 3–4 | Compared the same CLI workload and retained records across revisions. Kept existing capture and file limits. |
| 5–6 | Presence assertions add status metadata and avoid projecting the selected value. Existing tool inventory, outputs, and replay routing remain in use. |
| 7–9 | Checked malformed JSON, broken traversal, invalid array indices, conflicting definitions, redacted context, and nonexecution of invalid command assertions. This pass adds no writes, locks, or concurrent work. |
| 10–12 | Evaluated supported syntax, schema, lint, and diagnostic compatibility. Retained the existing runtime and package configuration. |
| 13–16 | Registered independent controls in the release suite, updated the suite reference and migration guide, and retained existing result and legacy comparison readers. |
| 17–18 | Implemented fixes and compared qualification on clean clones. |

## Verification
- The independent baseline controls confirmed that presence specifications were unsupported. A separate CLI probe demonstrated a false positive on the dotted selector. It returned the unpadded neighbor on the baseline and the requested padded key on the candidate, which correctly failed the mismatched expectation.
- Eight focused qualification controls passed, covering presence and absence, nulls, type-only assertions, conflict rejection, literal dotted keys, legacy JSON Pointer, tolerance, and evidence redaction.
- The Draft 7 validator passed eight schema controls and matched baseline admission across 15 repository examples. Presence and absence produced the same outcomes under the native VM and interpreter.
- All 404 native assertions and both snapshot runtimes passed on the candidate. The artifact guard and `git diff --check` passed.
- Historical admission matched on all 901 checksum-matched definitions. Nineteen definitions were unavailable or had changed bytes. No historical commands were executed.
- The full local release gate script exited zero on both clean revisions with Kujo 1.10.0. Independent qualification passed 166 of 166 baseline fixtures and 169 of 169 candidate fixtures. The candidate receipt SHA-256 was `55f5cac780003463a2268e366db4aa853127a6a8bb3e37ccf9a59696ff789de4`. The script skipped human release signoff because its enforcement flag was unset.
