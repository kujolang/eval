# Changelog

## [Unreleased]

- Build CI and Docker with Kujo 1.11.0. The minimum supported runtime remains 1.10.0.

## [2.0.0] - 2026-12-14

### Upgrade requirements

- Use Kujo 1.10.0 or newer. The release build pins Kujo 1.10.0.
- Update CI and workflow consumers to handle `run` exits 0 (passed), 1 (assertion failure), and 2 (inconclusive, incomplete, or invalid evaluation). Consume the recorded gate verdict and coverage for release decisions.
- Review the [release notes](docs/RELEASE_NOTES.md) and [migration guide](docs/MIGRATION.md) before updating an installed pin.

### Changes

- Bind Watchdog telemetry to saved Eval run IDs by default. Accept saved result envelopes and support bounded suite-only and nonpassing case projections.
- Check required JSON property types and optionally reject extra keys in file, inline, and command JSON. Preserve command redaction diagnostics when stdout is valid JSON with an incompatible root type.
- Keep case transitions visible when an inconclusive or unrecorded gate prevents attributing regressions. Show both recorded gate verdicts and transition counts, and add `compare --summary-only` for compact output.
- Report additional comparison-context changes alongside changed standard digests.
- Add presence, absence, and type-only assertions for file and command JSON. Preserve literal spaces inside dotted keys and tokenize dotted selectors with the native matcher.
- Verify retained history before viewing or appending when the manifest includes checksums, and keep checksums enabled across runs in that directory.
- Show the recorded gate verdict alongside history counts, and support `report --history --last N` for focused read-only inspection.
- Expand dry-run plans with effective paths, requested trials, coverage ceilings, known acceptance blockers, and optional per-case selection reasons.
- Support exact added, removed, and modified path expectations for directory comparisons. Preserve literal whitespace in directory filename checks and reject non-string patterns.
- Add JSON output to `diff` and `snapshots`. JSON diff distinguishes changed files from unavailable observations.
- Prevent shell export from replacing its source suite, including when the paths are aliases.
- Reject invalid custom output-redaction rules before evaluating a suite or launching a direct command. Classify malformed file regex assertions as invalid input. Pin Kujo 1.10.0 for regex diagnostics.
- Support JSON Pointer selectors for file, inline, and stdout value checks, including whole-document comparisons and literal punctuation in keys. Add opt-in redaction of compared values.
- Keep assertion outcomes stable when values, paths, and patterns contain text resembling evaluator diagnostics. Detect missing artifact inputs earlier during lint.
- Scan command policy tokens in native code to keep verification responsive for long valid commands.

- Evaluate exact structured stdout in memory while protecting redacted command evidence and environment values in persisted results.
- Distinguish missing JSON observations and malformed oracle definitions from product mismatches. Reject delimiter-only shape declarations.
- Translate wildcard patterns with bounded passes while preserving multiline, Unicode, and literal matching behavior.

- Limit comparison verdicts when configured worker limits differ, bound evidence failed verification, or matching suite definitions disagree on case observations. Explain changes to additional comparison context digests.

- Reject unrecognized acceptance keys, count each case once per required group, and enforce minimum trial counts through the standalone suite API.
- Apply the same stage allowlist preflight to dry runs and live execution.

- Validate case dependency graphs during lint, import, and watch admission. Reject malformed dependency lists instead of running dependent cases without their prerequisites.
- Validate and atomically publish generated suite definitions. Reject ambiguous import sources and unknown templates, preserve existing placeholders, and honor imported output and snapshot options.
- Report invalid starting definitions in watch mode and emit a JSON Lines result stream under `watch --json`.

- Prevent different snapshot names in one suite from updating the same baseline file. Bound snapshot diff line allocation and count file records without materializing every line.
- Emit saved history as JSON on request and reject report execution and rendering options used with history mode.

- Preserve whitespace in text expectations and file patterns, and validate timing, line-count and HTTP thresholds before observing the candidate.
- Distinguish missing HTTP observations and unreadable external reports from assertion mismatches.
- Check strict external-evaluator report bytes against declared evidence and require explicit boolean opt-in and valid identity metadata for subjective judgments.

- Include prerequisites in failed-case reruns, respect explicit selection, and deduplicate the failure-name projection across trials.
- Reject empty tag selections before executing suites.
- Validate receipt policy and lifecycle data, reconcile execution counters with case and trial evidence, and batch validation of case definition digests.

- Retain failed aggregate acceptance verdicts in JUnit, TAP, and GitHub summaries.
- Report accurate incremental Markdown summary changes and require a single report filename.
- Namespace Watchdog event IDs by trace and bound projected text labels.

- Preserve inherited suite policy settings in partial stage overlays. Reject malformed overlay keys and invalid command execution budgets.
- Account for unavailable prerequisites in dry runs. Honor cleanup failures when scheduling dependents and stopping after failure.
- Validate JSON shape keys, environment expectations and expected exit statuses before evaluation. Compare environment values exactly.
- Bound parallel prefetch to 32 MiB of admitted file sizes, honor case selection, and preserve observation order across snapshot updates.
- Reject malformed watch intervals and loop counts before polling.

- Preserve operator backups and prevent the machine summary from overwriting active suite or identity inputs.
- Check portable verdicts against saved observations, refresh evidence references after cached rendering, and include receipts in artifact checksums.
- Validate structured subject context and recorded receipts against their identity contracts. Apply numeric tolerance consistently to file and command JSON assertions.
- Bound comparison reads, reject manifest path aliases, and require an actual baseline envelope before replacing it.

- Reject ambiguous CLI arguments and invalid policy stages before running a suite. Validate explicit imports and surface missing or empty watched configurations.
- Reject inconsistent saved case evidence in comparisons and baselines. Identify interrupted trials and live, replay, model or experiment differences.
- Bind cached reports to the selected suite and reject execution flags on cached evidence. Preserve unreadable history, compare binary files by byte content, and export only enabled command cases with single-line labels.

- Verify receipt attempt and trial evidence against the recorded gate. Make directory checks inspect the actual tree or regular-file population, and enforce explicit, typed JSON expectations.

- Speed up HTML, JUnit, TAP, and NDJSON rendering, mixed-suite scheduling, failed-case selection, and backup retention.

- Speed up large-suite execution, linting, dry runs, cached reporting, comparison, and receipt verification. Add a paired CLI benchmark that independently checks result, report, and checksum parity.

- Record subsecond file-scale qualification measurements and include the benchmark in release changelog coverage.

- Batch quiet file-existence runs and reduce per-case admission and result processing overhead. Keep one filesystem probe and one evidence row per executed case.

- Measure file size from byte metadata, reject malformed thresholds, and compare files as binary data.
- Apply the same diagnostic size policy to content checks on the file fast path and the general path.

- Classify unavailable commands, interruption, and timeout before evaluating assertions or lifecycle results.
- Reject truncated stdout as assertion evidence, require a zero exit for timing checks, and measure the command length limit in UTF-8 bytes.

- Support bounded workspace file inputs for snapshots, preserve exact snapshot text, and require a successful command before comparing or updating a snapshot.
- Reject all supported snapshot-update forms in strict mode, distinguish missing or unreadable baselines from mismatches, and show added or removed empty lines in diffs.

- Preserve checksummed manifests during cached reporting and verify retained files before republishing.
- Share receipt binding checks with cached reporting and failed-case selection. Verify receipt aggregates against canonical case outcomes.
- Keep fresh and cached machine summaries aligned and show the executed assertion rate in compact output.

- Emit clean JUnit, TAP, and NDJSON on the CLI. Reject unsupported report formats before execution.
- Preserve valid Unicode and attribute whitespace in JUnit, isolate TAP directives from case labels, and flag missing case evidence in both formats.
- Preserve Markdown table boundaries and invalidate incremental caches when the report renderer changes.

- Validate comparison input as run data and include seed and snapshot-update mode in comparison eligibility.
- Verify an existing digest-named baseline archive before replacing the live baseline. Archive the same bytes checked under the lease.
- Match failed cases by stable ID across display-name changes. Older results without case IDs still match by name.
- Plan prerequisites before dependent cases, reject unknown or cyclic dependencies before execution, and support reproducible text seeds.
- Bind `--only-failed` to the saved run for the same suite. Preserve blocked status and evidence validity across repeat cohorts.
- Keep watch mode active through completed failed evaluations and return the most recent outcome at its polling limit.
- Publish a coherent set of run artifacts when a report executes a suite. Reject damaged cached runs and reserved summary-channel paths before invoking suite hooks.
- Verify the full checksum inventory, check receipt policy and case identities, and match cached report bytes before reuse.
- Freeze a CLI invocation's suite definition across trials, honor suite worker defaults, bound selected JSON reads, and let idle watchers sleep.
- Add exclusive case outcomes, policy verdicts, explicit coverage and incomplete-run exit status.
- Preserve lifecycle, retry and repeated-trial observations.
- Add digest-bound receipts, case-aware comparisons and auditable baselines.
- Add external evaluator artifacts, file digests and numeric tolerances.
- Qualify behavior with independent known outcomes, deliberate mutations and offline historical corpus validation.
- Keep guarded file evaluation within the existing scale budget by reusing normalized definitions and avoiding duplicate scheduling and success-message classification. Preserve result order, case digests and attempts.

- Save snapshot updates atomically, limit mismatch output to 64 KiB, list only regular snapshots in filename order, and reject symlink leaves.
- Require the release suite process to exit successfully and verify its artifact checksums and assurance receipt before accepting its summary.
- Use temporary path templates that work with both BSD and GNU `mktemp`.
- Align the scheduled compatibility workflow with the pinned runtime, run the packaged Docker smoke check in CI, and point the manifest smoke script at the passing release suite.

## [1.1.0] - 2026-10-14

- Portable evaluation-result evidence, Watchdog correlation, repaired configuration and CLI contracts, and redacted persisted command evidence. Package version 1.1.0 retains result contract 2.0.0; requires Kujo 1.8.1.

### Included changes

### FEATURE
- Added `evaluation-result.json` using the producer-neutral
  `kujo.evaluation-result/v1` contract, optional `--subject-context`, embedded
  evidence references, and manifest/summary-channel discovery without changing
  Eval pass/fail exit semantics.

### FIX
- Keep run/report JSON output free of progress lines and redact command strings in check evidence with the configured output policy before persistence.
- Execute coverage, CLI integration, and control-contract assertions explicitly in CI and distinguish fixture-output parity from assertion execution; repaired coverage expectations now exercise the published runtime rather than silently snapshotting empty output.
- Enforce comma-separated JSON shape requirements when no nonempty `required_keys` array is supplied; missing keys now fail instead of passing trivially.
- Refresh the runtime pin to released Kujo 1.8.1 and the Docker builder to its supported Rust toolchain; align tests with the v2 result envelope. Snapshot updates explicitly replace existing snapshots, and line-count checks preserve trailing newlines.
- Moved importable contract metadata to `src.eval_core` so library discovery and tests do not execute the CLI dispatcher; refreshed stale command/report-format assertions and restored the documented init example.
- Corrected the release-gate example to use the file-size check's `bytes` parameter; the artifact contract now verifies its 100-byte threshold instead of silently accepting the zero default.
- Made built-in command-name patterns token-aware, preventing false positives such as `concurrent` while preserving substring checks for destructive shell and path fragments.
- Preserved per-test `skip`, `tags`, and `depends_on` directives during config validation, and stopped dependent tests from executing after a prerequisite failure.
- Preserved the documented `setup`, `teardown`, `before_each`, and `after_each` suite hooks during config validation.
- Fixed valueless CLI switches such as `--summary-only`, `--artifact-checksums`, `--history`, and incremental-report flags so they no longer consume the following positional argument.
- Propagated snapshot write failures from `snapshot_matches` update mode instead of reporting a false success.
- Escaped suite names, test names, and failure messages in JUnit XML attributes.

## 1.0.0 — 2026-08-08 — Production Release

### FEATURE
- Added a production-usable multi-stage `Dockerfile` that compiles the Kujo runtime from pinned `RUNTIME_VERSION` (with optional `KUJO_RUNTIME_REF` override) and runs `eval` via `kujo run main.kujo`.
- Added `examples/strict_enterprise_policy_gate.json` with minimum-privilege command/path/env policy defaults and redaction audit mode.
- Added `examples/sandbox_adjacent_policy_gate.json` for constrained fixture-only policy boundaries.
- Added `init --from-scout <path>` as an alias for `--from` to align Scout workflow docs with CLI behavior.
- Added `policy-explain` CLI command and `policy_explain_config` support to print effective merged command/path/env policy by stage.
- Added deterministic contract fixtures under `examples/fixtures/contracts/` for `summary.json`, `cli-summary.json`, `artifact-manifest.json`, and `policy-explain` payload validation.
- Added policy explain risk telemetry (`risk_score`, `risk_tier`, `risk_hints`) to support enterprise policy posture review.
- Added schema-driven lint diagnostics (`lint_config_file`) with stable error codes, locations, and actionable suggested fixes.
- Added named `path_policy_profile` presets (`open`, `ci-restricted`, `release-deny-default`) for top-level suites and stage overlays.
- Added richer JSON-path assertions for `json_value_equals` and `command_stdout_json_path_equals`, including array index traversal and `expected_type` checks.
- Added incremental report generation controls via `save_report_with_options` and command-level `--incremental` support.

### TWEAK
- Compacted CLI help rendering in `src/cli.kujo` behind a local `print_lines` helper while preserving the rendered help text.
- Updated README count verification to tolerate compact help text storage instead of requiring one literal `print(...)` call per help row.
- Extended `scripts/verify_docs_command_parity.sh` to validate strict-enterprise and sandbox-adjacent quickstart bundles.
- Extended `scripts/verify_docs_command_parity.sh` to validate the Scout ecosystem import path (`init --from-scout`) and broadened parity reporting to docs-wide scope.
- Added `.dockerignore` defaults to keep VCS metadata, transient eval outputs, and logs out of container build context.
- Added optional human signoff enforcement controls to `scripts/release_quality_gates.sh` via `KUJO_EVAL_REQUIRE_RELEASE_SIGNOFF` and `KUJO_EVAL_RELEASE_SIGNOFF_FILE`.
- Added changelog coverage gate to `scripts/release_quality_gates.sh` to fail when behavior-affecting changes land without `CHANGELOG.md` updates.
- Cleaned committed `tests/*.out` artifacts and standardized `.gitignore` to `tests/*.out` for runtime-generated outputs only.
- Updated CLI integration tests to resolve `KUJO_BIN` from environment with a `kujo` fallback instead of using a machine-specific absolute path.
- Updated the pinned Kujo runtime ref to the live `main` commit `108b87f83fbaf52372b32c9e90e023953d0b77b6` so runtime bootstrap and CI fetches remain functional.
- Updated CLI help/completion surface to include `policy-explain` and `verify-manifest` and surfaced incremental report metadata in JSON summaries.
- Updated schema policy fields to stage-aware `path_policy_mode` behavior (`open`/`allowlist-required`) for clearer governance defaults.

### FIX
- Fixed command-policy allowlist matching so commands allowed by later entries in `allowed_commands` are accepted without prefix-matching similarly named commands.
- Corrected release/supply-chain documentation gates to validate the actual root `CONTRIBUTING.md` and `SECURITY.md` governance files.
- Hardened command safety evaluation in `src/checks.kujo` by normalizing case/whitespace before policy and dangerous-pattern checks.
- Added security regression coverage for uppercase dangerous-command bypass attempts.
- Restored stable report rendering flow after malformed patch collision in `src/report.kujo` and validated with full suite passes.
- Fixed an unbound-variable bug in `scripts/verify_docs_command_parity.sh` so Scout import parity checks execute deterministically.
- Fixed release and parity gates so generated `.out` baselines are produced and cleaned inside the gate instead of depending on stale ignored local files.

### SECURITY
- Added strict command policy enforcement controls for CI/release stages (`require_command_policy`) with stage overlay support.
- Added path allowlist enforcement mode for guarded stages and expanded policy introspection for command/path/env controls.
- Added validation and lint diagnostics for invalid path policy profiles, including stage-overlay profile names.
- Added outbound HTTP host governance for network checks with `allowed_http_hosts`/`blocked_http_hosts` and blocked-host precedence.
- Added organization-specific redaction extension patterns (`redact_output_patterns`) for command output sanitization.

### PERFORMANCE
- Added deterministic mixed-suite parallel scheduling heuristics and benchmark coverage for mixed check workloads.
- Extended deterministic parallel file fastpath to include `file_line_count`, `file_matches_glob`, and `file_matches_regex` with cache metrics (`cache_metric_*`) in run/report payloads.
- Added benchmark trend slope regression gating with rolling history and stage gate controls in `scripts/release_quality_gates.sh`.

### CI
- Expanded `.github/workflows/ci.yml` to a Linux + macOS matrix.
- Added Ubuntu CI coverage to build the pinned-runtime Docker image (`docker build`) and validate container workflow integrity.
- Added CI guard to reject tracked `tests/*.out` artifacts.

### DOCS
- Added canonical-example and generated/bulk search hygiene guidance for agents and contributors.
- Shortened the README quick start to a minimal runnable path with expected output signals.
- Updated local test command documentation to show the clean-checkout baseline generation step.
- Labeled `examples/basic_suite.json` as an expected-fail reporting demo.
- Added VM-first migration guidance for legacy interpreter-era commands in `README.md`.
- Added migration notes in `docs/agent-notes.md` and `docs/eval-suite-reference.md` to keep command guidance internally consistent.
- Added enterprise quickstart risk-tier matrices and copy/paste profile guidance in `README.md`, `docs/QUICKREF.md`, and `docs/COOKBOOK.md`.
- Added repository layout rationale in `README.md` explaining why `main.kujo` and package/governance files stay at root while implementation lives in `src/`.
- Documented path policy profiles in `README.md`, `docs/eval-suite-reference.md`, `docs/SECURITY.md`, `docs/API_REFERENCE.md`, and `docs/QUICKREF.md`.
- Added container build/run documentation in `README.md` for pinned-runtime Docker workflows.
- Added `docs/release-signoff.md` template and runbook guidance for optional human approval enforcement in release gates.
- Updated `docs/ECOSYSTEM.md` Scout import example to use canonical `kujo run main.kujo init --from-scout ...` invocation.
- Added generated command inventory docs (`docs/COMMAND_INVENTORY.md`) with freshness checks via `scripts/generate_command_inventory.sh --check`.
- Updated release runbook guidance for benchmark trend slope environment overrides and command inventory verification.
- Corrected `kennel.toml` package status notes to reflect the actual CLI/test surface and remaining release workflow tasks.

## 0.3.1 — Production Hardening Release

### FEATURE
- `--quiet` flag: suppresses per-test output for CI pipelines (summary only)
- `--verbose` flag: prints full check details as tests execute
- Real timing support: `duration_ms` now records actual elapsed time via `time()`
- Flaky test retry: `"retry": N` field in test definitions auto-retries failures
- `describe_module()` contract discovery function on main.kujo
- Enhanced `redact_sensitive`: now also catches `token=`, `api_key=`, `apikey=` patterns

### SECURITY
- Expanded `DANGEROUS_PATTERNS`: added `nc`, `ncat`, `telnet`, `eval`, `$(`, backtick, `; rm`, `|| rm`, `&& rm` patterns

### TWEAK
- `describe_common_module()` bumped to contract version `2.0.0`
- Removed dead `DEFAULT_TIMEOUT` constant from config.kujo
- Removed redundant `export dict_get_or`/`export normalize_string` re-exports from config.kujo
- Removed unused `generate_markdown_report` import from main.kujo
- Updated checks.kujo header docs to reflect envelope shape and 20 check types
- `kujo.toml` bumped to version `0.3.0` with description

### FIX
- All `has_key(...) == 1` → `== true` for interpreter mode compatibility
- All `contains(...) == 0/1` → `== false/true` across checks.kujo and eval_core.kujo
- All `found == 0/1` → `== false/true` in file_contains/file_does_not_contain
- `.gitignore` updated to include `tests/cli_integration_tests.out`
- Cleaned stale `.out` files from tests/ directory

### DOCS
- README: added quiet/verbose, retry, timing, describe_module, expanded features list
- README: updated Quick Start with more examples, Command Reference with new flags
- README: updated Repository Layout with all test suites and examples dir
- main.kujo: updated usage header with all 7 commands and `--format` flag

---

## 0.3.0 — Blocked Items Resolution & Docs Finalization

**Status**: All 44 of 44 planned items complete. See `docs/improvement-checklist.md` for full tracking.

### REFACTOR
- Standardized result dict envelope (`{ok, error, data}`) across all 8 modules: `checks.kujo`, `snapshot.kujo`, `config.kujo`, `report.kujo`, `eval_core.kujo`, `main.kujo`, and all 3 test suites
- Contract version bumped to `2.0.0` (breaking change to result shapes)
- `make_result`, `make_success_result`, `make_error_result` helpers in `src/common.kujo`
- All `path_exists(...) == 0` comparisons replaced with `== false` for interpreter mode compatibility

### FEATURE
- HTML report output with self-contained inline CSS, summary cards, pass rate bar, colored results table, and collapsible `<details>` sections for failures
- `--format <md|html>` CLI flag for choosing report output format
- XSS-safe HTML escaping for test names and messages
- Snapshot diff rendered in `<pre>` blocks within collapsible failure details

### TWEAK
- Removed `timeout_seconds` from default `init_config` template (Kujo runtime has no process timeout mechanism)
- Added documentation comment in `run_shell` explaining timeout limitation and future implementation path
- `save_report` and `print_report` now accept optional `format` parameter

### DOCS
- `docs/blocked-items-checklist.md`: All 22 sub-items marked complete across items 3.4, 5.6, 6.4
- `docs/improvement-checklist.md`: All 44 items marked complete; completion tracking table updated
- `README.md`: Roadmap updated to reflect 44/44 completion, HTML format added, blocked section removed

---

## 0.2.0 — Checklist Completion Release

**Status**: 41 of 44 planned items complete. 3 items blocked (documented in `docs/blocked-items-checklist.md`).

### FEATURE
- 8 new check types: `file_matches_glob`, `output_matches_glob`, `json_value_equals`, `file_size_greater_than`, `file_size_less_than`, `env_var_equals`, `stdout_json_matches_shape`, `http_status` (now 20 total)
- JUnit XML and TAP report output formats (`generate_junit_report`, `generate_tap_report`)
- Test name filtering: `--filter`, `--exclude` CLI flags
- Test tags/categories: `--tags`, `--skip-tags` CLI flags, `tags` field in test definitions
- Suite-level hooks: `setup`, `teardown`, `before_each`, `after_each` commands
- `--only-failed` rerun mode (loads `last_failures.json`)
- Per-test progress output (`[PASS]`/`[FAIL]`)
- `--rerun` flag for `report` command
- `is_command_safe()`: blocks dangerous shell patterns (rm -rf, sudo, chmod, etc.)
- `is_path_safe()`: blocks `..` traversal and system directory access
- `redact_sensitive()`: scrubs API keys, tokens, passwords from output
- `src/cli.kujo`: extracted CLI argument parsing from main.kujo
- CLI integration test suite (`tests/cli_integration_tests.kujo`)
- Security regression test suite (`tests/security_tests.kujo`)
- Release quality gates script (8 checks)
- Supply-chain policy check script (8 checks)
- Compatibility matrix CI workflow
- Pinned Kujo runtime version (`RUNTIME_VERSION`)

### TWEAK
- Created `src/common.kujo` shared utilities module (~120 lines of duplication eliminated)
- Exported `run_shell` for testability
- `command_report` now loads cached results from `last_run.json` instead of re-running
- `command_run` saves `last_run.json` and `last_failures.json` after each run
- `--update-snapshots` CLI flag now correctly threads through to snapshot checks
- Removed inline imports from function bodies (moved to top-level)
- Replaced all `arr[len(arr)] := value` with `push()` for VM compatibility
- Fixed positional arg indexing in `command_run`, `command_report`, `command_compare`
- Removed `#` comments from example JSON files (invalid JSON)
- Renamed `test` variable to `tdef` in config.kujo (Kujo reserved keyword)
- Exported `dict_get_or` and `normalize_string` from config.kujo
- Moved `eval.json` self-check to `examples/self_check.json`

### SECURITY
- Command allowlisting with `DANGEROUS_PATTERNS` blocklist
- Path boundary enforcement for all file check functions
- Output redaction for sensitive data patterns
- Config size/depth limits: MAX_CONFIG_SIZE (1MB), MAX_TESTS (1000), MAX_STRING_LENGTH (10K)

### DOCS
- `docs/ARCHITECTURE.md`: data flow, module map, design decisions
- `docs/CONTRIBUTING.md`: development workflow, code conventions
- `docs/SECURITY.md`: security model, known limitations
- `docs/agent-notes.md`: 11 documented Kujo runtime quirks
- `docs/blocked-items-checklist.md`: step-by-step plans for 3 blocked items
- Updated README with all 20 check types, new flags, and current repo layout

### REFACTOR
- Extracted `src/cli.kujo` from main.kujo (~80 lines)
- Created `src/common.kujo` with shared utilities and result-building helpers
- Added `make_check_error` and `make_check_success` helpers

---

## 0.1.0 — Initial Release

- **FEATURE**: 12 deterministic eval checks
- **FEATURE**: Markdown report generation
- **FEATURE**: Snapshot testing with unified diff
- **FEATURE**: Run comparison for regression/improvement detection
- **FEATURE**: JSON output mode for CI pipelines
- **FEATURE**: `init` command to scaffold eval suites
- **FEATURE**: Contract version API (`1.0.0`)
- **TWEAK**: Long array syntax and explicit conditionals for Kujo runtime compatibility
- **TWEAK**: Structured result contracts across all check types
