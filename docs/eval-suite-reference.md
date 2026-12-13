# Eval Suite Reference

Complete reference for the `eval.json` suite configuration format.

## Top-Level Fields

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `name` | string | Yes | — | Suite name, used in report titles |
| `description` | string | No | `""` | Human-readable suite description |
| `version` | string | No | `"0.0.0"` | Suite version for tracking |
| `output_dir` | string | No | `"./eval_results"` | Directory for report output |
| `snapshot_dir` | string | No | `"./snapshots"` | Directory for snapshot files |
| `timeout_seconds` | int | No | — | Suite-level timeout budget (seconds) propagated to command checks; timed-out commands are terminated. |
| `parallel_workers` | int | No | `1` | Opt-in worker count for independent file-check parallel fast path. `1` keeps serial execution. |
| `policy_profile` | string | No | `""` | Optional preset: `strict-ci`, `local-dev`, or `release-gate` |
| `require_command_policy` | bool | No | `false` | When true, command-backed checks in enforced stages (`ci`/`release`) require allowlist policy inputs. |
| `path_policy_mode` | string | No | `"open"` | Path policy mode: `open` or `allowlist-required`. In enforced stages, `allowlist-required` fails closed unless allowlists are present. |
| `path_policy_profile` | string | No | `""` | Optional named path-policy preset: `open`, `ci-restricted`, or `release-deny-default`. Explicit `path_policy_mode` and `allowed_paths` override profile defaults. |
| `allowed_commands` | array | No | `[]` | Explicit command allowlist. |
| `allowed_command_patterns` | array | No | `[]` | Command pattern allowlist (substring or token mode). |
| `blocked_arg_patterns` | array | No | `[]` | Denied argument/pattern substrings evaluated before command execution. |
| `allowed_paths` | array | No | `[]` | Path allowlist used by file-backed/path-backed checks. |
| `allowed_env_vars` | array | No | `[]` | Environment variable allowlist for `env_var_equals`. |
| `redaction_audit_mode` | bool | No | `false` | Include redaction telemetry fields in command-check details. |
| `redact_output_patterns` | array | No | `[]` | Organization-specific output redaction patterns layered on built-ins. |
| `policy_stage_overlays` | object | No | `{}` | Stage-specific policy overrides keyed by `local`, `ci`, `release` (selected via `--policy-stage` or `KUJO_EVAL_POLICY_STAGE`) |
| `stop_on_failure` | bool | No | `false` | Stop scheduling cases after an assertion or case lifecycle failure |
| `history_retention_runs` | int | No | `200` | Max entries retained in `history.json` |
| `aux_artifact_retention_files` | int | No | `25` | Maximum retained backups of Eval-owned output artifacts in the output directory |
| `artifact_checksums` | bool | No | `false` | Include SHA-256 checksums in `artifact-manifest.json` for generated artifacts |
| `tests` | array | Yes | — | Array of test definitions |

Eval validates custom redaction patterns with the runtime's regex engine before running hooks or checks. Invalid suite rules, stage overlays, and case rules are rejected with the field and list index. Valid patterns that match nothing leave output unchanged.

## Policy Profiles

`policy_profile` controls command/path/env defaults across the suite. A stage overlay changes the fields it explicitly supplies. Other fields inherit suite or profile defaults. An explicit list replaces the inherited list. `path_policy_profile` is narrower: it only expands path-policy defaults and can be used either at top level or in `policy_stage_overlays`.

| Path Profile | Default Behavior |
|--------------|------------------|
| `open` | Uses `path_policy_mode: "open"` with no path allowlist. |
| `ci-restricted` | Uses `path_policy_mode: "allowlist-required"` and allows common repository-owned docs, schema, examples, source, and tests paths. |
| `release-deny-default` | Uses `path_policy_mode: "allowlist-required"` and allows only release artifacts, snapshots, fixtures, schema, and release signoff docs by default. |

Example stage overlay:

```json
{
  "policy_stage_overlays": {
    "release": {
      "path_policy_profile": "release-deny-default",
      "allowed_paths": ["./eval_results", "./snapshots", "./examples/fixtures", "./schema", "./docs/release-signoff.md"]
    }
  }
}
```

## Test Definition

Each test in the `tests` array:

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | string | Yes | Test name for reporting |
| `description` | string | No | Optional test description |
| `check` | string | Yes | Check type (see below) |
| `params` | object | Yes | Check-specific parameters |
| `skip` | bool | No | Set `true` to skip this test |
| `retry` | int | No | Number of retries on failure (default: 0) |
| `timeout_seconds` | int | No | Per-test timeout budget (seconds) for command checks; overrides suite `timeout_seconds` when set |
| `tags` | array | No | String tags for filtering (`--tags`, `--skip-tags`) |
| `depends_on` | array | No | Prerequisite case names. A prerequisite must pass its assertion and cleanup for a dependent to run |

## Check Parameters

Text assertions preserve whitespace in nonempty substring expectations, including spaces and newlines. File glob and regex assertions use the complete file text. Glob patterns containing `*` or `?` match the complete observation, and literal glob patterns match as substrings.

Environment equality checks compare exact values and record the variable name and whether it was present. Command JSON shape and value checks evaluate the original complete stdout in memory. When the redaction policy protects that stdout, Eval suppresses the command and compared values in retained evidence, with a redaction hit count available in audit mode. Text and snapshot command checks continue to evaluate redacted stdout.

### `command_succeeds`

```json
{
  "check": "command_succeeds",
  "params": {
    "command": "echo hello"
  }
}
```

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| `command` | string | Yes | Shell command to execute |

Shell commands are limited to 32 KiB of UTF-8 text after trimming. Eval interprets shell statuses 126 and 127 as evaluator errors. A signal interruption reported by the runtime is cancelled, and a deadline is timed out. Other nonzero statuses remain valid observations for failure, exit-code, and output assertions. Timing checks and command-backed snapshots require exit zero.

Checks that inspect stdout require a complete capture. If stdout exceeds the 10 MiB capture limit, Eval returns an evaluator error and records that the capture was truncated. Diagnostic preview text does not participate in an assertion.

### `command_fails`

```json
{
  "check": "command_fails",
  "params": {
    "command": "exit 1"
  }
}
```

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| `command` | string | Yes | Shell command expected to fail |

### `exit_code_equals`

```json
{
  "check": "exit_code_equals",
  "params": {
    "command": "my-tool validate",
    "expected": 2
  }
}
```

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| `command` | string | Yes | Shell command to execute |
| `expected` | int | Yes | Expected exit code |

### `file_exists`

```json
{
  "check": "file_exists",
  "params": {
    "path": "./output/result.txt"
  }
}
```

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| `path` | string | Yes | File path to check |

### `file_does_not_exist`

```json
{
  "check": "file_does_not_exist",
  "params": {
    "path": "./output/temp.txt"
  }
}
```

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| `path` | string | Yes | File path that should NOT exist |

### File size and equality

Use `file_size_greater_than` or `file_size_less_than` with `path` and a nonnegative `bytes` threshold. Eval compares the file's metadata byte count, including for binary artifacts. Equality at the threshold fails either strict inequality. The default threshold is zero when omitted. A malformed or negative explicit threshold is invalid input.

Use `two_files_equal` with `path_a` and `path_b` for exact byte equality. A missing, unreadable, or non-regular input is an evaluation error. The runtime's file-read limits apply to equality checks.

### `file_contains`

```json
{
  "check": "file_contains",
  "params": {
    "path": "./output/log.txt",
    "expected": "SUCCESS"
  }
}
```

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| `path` | string | Yes | File path to read |
| `expected` | string | Yes | Substring to find in file |

### `file_does_not_contain`

```json
{
  "check": "file_does_not_contain",
  "params": {
    "path": "./output/log.txt",
    "expected": "ERROR"
  }
}
```

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| `path` | string | Yes | File path to read |
| `expected` | string | Yes | Substring that should NOT be in file |

### `output_contains`

```json
{
  "check": "output_contains",
  "params": {
    "command": "my-tool status",
    "expected": "running"
  }
}
```

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| `command` | string | Yes | Shell command to execute |
| `expected` | string | Yes | Substring expected in stdout |

### `output_does_not_contain`

```json
{
  "check": "output_does_not_contain",
  "params": {
    "command": "my-tool status",
    "expected": "ERROR"
  }
}
```

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| `command` | string | Yes | Shell command to execute |
| `expected` | string | Yes | Substring that should NOT be in stdout |

Environment equality requires an explicit string expectation and compares it exactly. An unset variable fails an empty-string expectation.

### `json_matches_shape` and `stdout_json_matches_shape`

Check top-level property presence and types in one observation. Eval rejects invalid shape options before launching a command.

```json
{
  "check": "json_matches_shape",
  "params": {
    "path": "./output/data.json",
    "required_keys": ["id"],
    "required_types": {"name": "string", "status": "string", "duration_ms": "number"},
    "allow_extra_keys": false
  }
}
```

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| `path` | string | Conditionally | Path to JSON file (or use `json`) |
| `json` | string | Conditionally | Inline JSON string (or use `path`) |
| `command` | string | For stdout | Run one command and parse its complete JSON stdout |
| `required_keys` | array | No | Required top-level keys |
| `shape` | string | File or inline only | Comma-separated key names used when `required_keys` is empty |
| `required_types` | object | No | Map of required property names to types. Use `string`, `number`, `int`, `float`, `bool`/`boolean`, `array`, `object`/`dict`, or `null`. |
| `allow_extra_keys` | boolean | No | Defaults to `true`. Set `false` to allow only the properties named by the other shape options. With no required properties, this requires `{}`. |

Type requirements imply presence. A null property matches `null`, a missing property fails, and numeric strings fail `number`. Property names in `required_types` are literal. A check records missing properties, type mismatches, or disallowed extra properties without recording compared property values. Use [JSON value assertions](#json_value_equals-and-command_stdout_json_path_equals) for nested properties. With no shape options, the file check accepts JSON objects and the stdout check accepts any valid JSON value.

### `json_value_equals` and `command_stdout_json_path_equals`

`json_value_equals` reads a JSON file selected by `path` or an inline JSON string supplied as `json`. The command variant reads complete stdout from a successful `command`.

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| `json_path` | string | Choose one | Dotted object keys and nonnegative bracket indices, such as `items[0].ready` or `[0][1]` |
| `json_pointer` | string | Choose one | [RFC 6901 JSON Pointer](https://www.rfc-editor.org/rfc/rfc6901.html#section-5). Use `""` for the root, `/` for an empty property name, `~0` for a literal tilde, and `~1` for a literal slash. |
| `expected` | JSON value | Choose one | Value to compare, including an explicit empty string or null |
| `expected_present` | boolean | Choose one | Require presence with `true` or a missing final property or array slot with `false` |
| `expected_type` | string | No | `string`, `number`, `int`, `float`, `bool`/`boolean`, `array`, `object`/`dict`, or `null` |
| `tolerance` | number | No | Nonnegative numeric tolerance for `json_value_equals` and `command_stdout_json_path_equals` |
| `redact_values` | boolean | No | Withhold compared values from result diagnostics. For commands, also withhold the command, policy diagnostics, and free-text capture errors. Defaults to `false`. |

Equality preserves JSON value types. A boolean `true` differs from the string `"true"`. Use `number` to accept either integer or floating-point representation. A bad path expression, missing input source, omitted expectation, or unsupported type name is invalid input. A missing or unreadable selected file is an evaluator error. Malformed JSON in an observed source, a valid path that fails to resolve, a type mismatch, or a value mismatch fails the assertion. A comma-separated shape must contain a property name when it is the declared shape.

Use `expected_present: true` to check that a property or array slot exists, including an explicit null, false, or empty string. Add `expected_type` to verify its type without supplying a value. With `expected_present: false`, the parent must resolve to an object or array and the final property or valid index must be missing. Malformed JSON, unresolved parents, and invalid index tokens fail the assertion. Presence checks omit compared values. `redact_values` also protects command diagnostics as documented above.

Use JSON Pointer for property names that contain dots, brackets, slashes, or whitespace at the ends of the selector. Dotted paths preserve whitespace inside the selector and trim whitespace around the complete selector. Array indices are zero-based decimal integers without leading zeroes. Numeric object keys use their literal spelling. The pointer is a JSON string and URI-fragment syntax is unsupported. Use unique object keys because the runtime JSON parser resolves duplicate names before Eval can inspect the object.

```json
{
  "name": "Portable artifact contract",
  "tests": [
    {
      "name": "JSON media type is supported",
      "check": "json_value_equals",
      "params": {
        "json": "{\"media.types\":{\"application/json\":[\"stable\"]}}",
        "json_pointer": "/media.types/application~1json/0",
        "expected": "stable"
      }
    }
  ]
}
```

Use `redact_values: true` when the selected value may contain sensitive data. A comparison records `values_redacted: true` and keeps its outcome. Selectors, check names, evaluation definitions, and the original source artifact remain in their usual locations. Keep secrets out of labels and selectors and protect the suite and input files separately.

### `snapshot_matches`

```json
{
  "check": "snapshot_matches",
  "params": {
    "name": "my-snapshot",
    "command": "my-tool --help",
    "snapshot_dir": "./snapshots",
    "update": "false"
  }
}
```

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | string | Yes | Snapshot identifier |
| `content` | string | Conditionally | Exact text to compare, including empty text and whitespace |
| `path` | string | Conditionally | Workspace-relative UTF-8 input file. Read limit is 8 MiB. |
| `command` | string | Conditionally | Capture redacted standard output from a successful command |
| `snapshot_dir` | string | No | Snapshot storage directory |
| `update` | boolean or string | No | Set `true`, `"true"`, or `"1"` to create or update a snapshot in standard mode |

Choose one observation source. Eval selects `content`, then `path`, then `command` when multiple sources are present. Empty literal content is valid. File inputs obey the path allowlist and require a regular file within the workspace. Snapshot commands must exit zero before Eval compares or writes their output. Missing or unreadable snapshots are evaluation errors. Differences against a readable snapshot are assertion failures. Strict evaluation rejects updates through either the case parameter or `--update-snapshots`.

Snapshot filenames retain ASCII letters, digits, periods, underscores, and hyphens. Other characters become underscores. If an update would target a file shared by distinct names in the suite, Eval rejects the run before setup. Filtering out the other case still leaves its baseline at the same path. Use distinct filenames or deliberately share exactly one snapshot name.

### `directory_diff`

```json
{
  "check": "directory_diff",
  "params": {
    "dir_a": "./expected_output",
    "dir_b": "./actual_output"
  }
}
```

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| `dir_a` | string | Yes | First directory to compare |
| `dir_b` | string | Yes | Second directory to compare |
| `expected_changes` | object | No | Exact relative paths in `added`, `removed`, and `modified`. Omitted groups are empty. |

Eval compares the trees recursively, including empty directories, entry types, regular-file sizes, and SHA-256 digests. Difference lists contain sorted paths relative to each root. A tree with unreadable entries, symbolic links, more than 10,000 entries, or more than 256 MiB of file data produces an evaluator error. Run the comparison against a stable tree.

By default the trees must be identical. To verify a known set of edits, add `"expected_changes": {"modified": ["manifest.json"], "added": ["assets", "assets/theme.css"]}` to the parameters. Additions exist only in `dir_b` and removals exist only in `dir_a`. An entry that exists in both trees with different contents or a different type is modified. A new directory and its children each count as entries. Specify each path once, using forward slashes. Missing or unexpected changes fail the assertion.

### `directory_contains`

Use `dir` for the directory, optional `pattern` for a case-sensitive filename substring, and optional `min_files` for the minimum number of matches (default 1). Whitespace in a pattern is literal. Omit the pattern or use an empty string to count all direct regular files. Subdirectories and symbolic links do not count. An incomplete listing produces an evaluator error.

### HTTP, timing, and line counts

HTTP status expectations accept integers from 100 to 599 and default to 200. Request failures or missing response data are evaluator errors. A valid response with a different status is an assertion failure. HTTP substring checks preserve whitespace in the text body and expectation.

`command_timing_less_than` accepts a nonnegative integer `max_ms`. `file_line_count` accepts a nonnegative integer expectation and `equals`, `greater_than` (`gt`), or `less_than` (`lt`). The line-count check includes the final newline-delimited record, even when it is empty. These checks continue to accept numeric strings for integer parameters.

### External evaluator results

Use the [external evaluator schema](../schema/external-evaluator.schema.json) for the report. Subjective evaluation requires an explicit JSON boolean `allow_judgment: true`. Optional rubric and model metadata must be valid when present. Strict runs match the bytes read by the check to the report digest in the declared evidence identity.

## Report Format

Reports are generated as Markdown with:

- Suite name and description
- Summary table (total, passed, failed, skipped, duration, pass rate)
- Overall pass/fail banner
- Per-test result table
- Detailed failure section with each failing test's parameters

## Exit Codes

- `0` — All tests passed
- `1` — One or more tests failed or configuration error

## JSON Output Mode

Use `--json` flag for machine-readable output:

## Runtime Mode Migration (VM-First)

Legacy command examples may show interpreter-first invocation:

```bash
kujo run main.kujo -- run --json
```

Current default guidance is VM-first execution:

```bash
kujo run main.kujo run --json
```

Use interpreter mode only when validating compatibility behavior across runtimes or investigating runtime-specific warnings.

Migration mapping:

- Legacy: `kujo run main.kujo --interpreter <subcommand> ...`
- Preferred: `kujo run main.kujo <subcommand> ...`
- Optional parity run: `kujo run main.kujo --interpreter <subcommand> ...`

For CI automation, prefer VM-first commands and validate pass/fail via exit code plus artifact outputs (`summary.json`, `artifact-manifest.json`).

```bash
kujo run main.kujo run --json
```

Output shape:

```json
{
  "ok": true,
  "suite_name": "...",
  "passed": 10,
  "failed": 2,
  "skipped": 0,
  "total": 12,
  "duration_ms": 500,
  "test_results": [...]
}
```

See [acceptance policy, coverage and identities](ASSURANCE.md), [external evaluators](EVALUATOR_EXTENSION.md), and [migration](MIGRATION.md) for the unreleased assurance contract.
