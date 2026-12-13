# Migration to explicit outcomes

Existing suite configuration remains the entry point. `acceptance` defaults to `standard`. Existing case names become case IDs unless explicit IDs are given. Names and effective IDs must be unique within a suite. Preserve an ID while renaming a case only when it represents the same requirement. Retain prior definitions rather than replacing their historical receipts.

| Earlier assumption | Current consumer behavior |
|---|---|
| Zero failed means success | Consume `gate.verdict` or the process status. Empty, fully skipped, and error-only evaluations cannot pass. |
| Skipped cases may also be marked passed | On legacy reads, skip takes precedence. For new records read `outcome` and use the compatibility booleans only as projections. |
| Product failure and configuration error both exit 1 | `run` uses 1 for failed assertions and 2 for inconclusive, execution or input problems. A failure to start the Kujo runtime can still have a runtime-specific code. |
| `last_run` shows only one trial | Repeats preserve all trials, with a summary and flattened rows keyed by case and trial. |
| `total = passed + failed + skipped` | Use `coverage.planned` and `outcomes`. Old aggregates do not encode blocked, timed-out or unvisited cases. |
| Check timeout or failed preparation is a defect | Observe `outcome`, `lifecycle` and the gate reason. |
| Compare indicates change whenever aggregate totals change | Use eligibility and case-level transitions. A change of population is visible. |
| A pinned v1 adapter admits only process exits 0 and 1 | Keep the existing engine pin until the adapter handles 2 as incomplete and validates `indeterminate` separately. |
| Parallel mixed execution can reorder command and file checks | Suites with potential command or hook effects preserve author order. Independent file-only workloads retain their fast path. |
| JSON equality coerces values to text or treats `int` and `float` as synonyms | Supply an explicit JSON expectation of the intended type. Use `number` for either numeric representation, and use well-formed dotted keys and bracket indices. |
| Directory equality checks the immediate filenames and readable text | Compare bounded trees of regular files and directories, including binary contents. Replace symbolic links with regular fixture entries when the contents are part of the assertion. |
| Receipt digest agreement is enough to verify a repeated run | Retain each trial, its attempts, and the flattened observations. Verification checks whether they agree with the summary and gate. |

CLI options with values accept either `--option value` or `--option=value`. Correct unknown flags, missing values and extra positional arguments before rerunning the command. If `KUJO_EVAL_POLICY_STAGE` is set, use `local`, `ci` or `release`. An explicit `--policy-stage` overrides the variable.

Explicit `init --from` and `--from-scout` imports require a valid JSON array of cases in a file up to 1 MiB. Choose one import source and omit `--template` when importing. The generated `eval.json` must also fit the 1 MiB suite limit. Template initialization requires a new `eval.json` path and reports an existing file as a structured error. A successful explicit import replaces `eval.json` atomically.

Use an array of case names for prerequisites in `depends_on`. Eval still accepts the legacy literal `false` as an empty list. The linter, importer, and runner reject unknown references and cycles. `watch` accepts a positional config path or `--config`. An invalid initial definition, empty edit, or unreadable update produces a diagnostic and leaves an incomplete status until a subsequent evaluation succeeds. A valid starting definition is checked without running the suite. With `watch --json`, stdout contains one JSON result object per line and progress appears on stderr. An unchanged valid suite produces no result object.

A cached `report` must match any explicitly selected configuration. Use `--rerun` to change the configuration or execution flags. Use `--dry-run` to plan a new evaluation, or omit the configuration to render historical evidence from its output directory.

A reused output directory with unreadable or malformed `history.json` returns exit 2 before running cases. Preserve that file for investigation and choose a new output directory. The history limit is 8 MiB. Set `history_retention_runs` to bound the retained history.

Consumers of environment equality results should read the outcome and presence flag. JSON command value results with `values_redacted: true` omit both compared values. This applies to reports, saved attempts, and JSON output.

`diff` compares binary or text files up to 128 MiB and reports byte sizes. `export` emits commands from enabled command cases. Run the Eval suite for lifecycle hooks, policy enforcement, assertions and receipt generation.

Archived suites should be validated offline and left in place. The compatibility harness reads original hashes and invokes configuration admission only. Historical outcomes remain historical. Legacy reports can be rendered and compared descriptively, but they do not gain absent identity or coverage by being read through the current CLI. Choose a fresh output directory and emit a new receipt for a new strict gate.

Comparison consumers can read each recorded gate verdict and the counts of case transitions. A saved run with modern identity and an inconclusive or unrecorded gate limits comparison eligibility. Its case transitions remain available. The default response still includes case rows; opt in to `compare --summary-only` for automation that needs only comparison status and counts.

Cached reports preserve the evaluation ID and refresh the derived evidence references. Reference IDs are opaque and can change when artifact bytes change or a new run writes the same output path. A cached report also adds an existing receipt to older manifests that omitted it.

Supply an object to `--identity`. If using `--subject-context`, give each supplied subject ID a non-empty string and list each input evidence ID once. Keep the summary channel separate from configuration and identity inputs.

JSON equality checks still accept existing dotted `json_path` values. Use `json_pointer` instead to select whole documents or property names containing punctuation or whitespace. Consumers can read either locator field in check details. File existence, size, and equality checks with missing required path parameters now produce `invalid_input` and exit 2. Environment checks rejected by their allowlist also produce `invalid_input`. Assertions still fail normally when an observed file presence, size, or content differs from its expectation.

Upgrade the Kujo runtime to 1.10.0 or newer before running Eval. Eval now rejects malformed or blank custom redaction rules at suite admission. Correct the indexed rule or remove it if it was unused. A malformed `file_matches_regex` expression produces `invalid_input` instead of an assertion mismatch.

`directory_contains` treats leading and trailing spaces in `pattern` as part of the filename substring. Remove spaces that were only for formatting. Omit `pattern` or use an empty string to count all direct regular files. Non-string patterns now produce `invalid_input`.

Dotted JSON selectors preserve spaces inside each segment after trimming the complete selector. Remove spaces that were only for formatting. Use JSON Pointer when the first or last key itself includes whitespace at the edge of the selector.
