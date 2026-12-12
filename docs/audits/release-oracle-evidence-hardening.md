# Eval assertion and external evidence hardening

Repository `kujolang/eval`, branch `main`. Starting revision `f868d90c1099dc7b1bdb2276de61ba51aad8d494`. Verified product revision `439c0909c4472ebe5147686e2e248a50f44b53bd`. Eval evaluates deterministic observations and publishes evidence for local and downstream gates. This pass reviewed text, numeric, HTTP, and external evaluator checks, including parallel cached file observations and strict evidence binding. The pinned Kujo dependency and output contracts remain available.

## Baseline and findings

The release workflow ran against an isolated baseline. Six independent controls reproduced the findings below on that revision. The HTTP control used a fixture server bound to loopback and a separate unavailable socket. The external report control used two benign offline observations with the same verdict and different resource data.

| ID | Priority | Finding | Implemented correction and verification |
|---|---|---|---|
| O01 | P0 | Text checks trimmed the literal expectation. Leading and trailing spaces could create false positive and false negative results, and a newline by itself could not be asserted. | Preserve nonempty literal expectations in file, stdout, and HTTP text checks. Reuse complete cached file observations, including empty text. `literal_text_whitespace`. |
| O02 | P0 | File glob and regex checks changed the observed text before running the pattern and trimmed the pattern itself. | Preserve full file observations and pattern text. Exercise serial, mixed, and parallel file paths. `file_patterns_match_exact_observation`. |
| O03 | P0 | Malformed timing and line-count thresholds fell back to numeric defaults, and invalid line comparisons were reported as product failures. | Validate thresholds and operators before launching commands or reading files. Retain numeric-string input and historical line counting. `reject_invalid_case_thresholds`. |
| O04 | P0 | Strict external report preflight and finalization checked the declared evidence, but the check could observe different report bytes between those operations. | Compare the digest of the exact bytes read by the assertion against the declared evidence digest before decoding the result. `strict_external_bytes_match_bound_artifact`. |
| O05 | P0 | A non-boolean setting could enable subjective judgment, and some invalid optional evaluator fields were discarded. | Require explicit boolean opt-in and validate typed rubric and model metadata whenever present. Distinguish unreadable reports from malformed results. `external_oracle_enforces_opt_in_and_optional_fields`. |
| O06 | P0 | Invalid HTTP status expectations could become defaults. Transport failure was projected as a failed assertion. | Validate expected status before a request. Surface unavailable or unusable responses as evaluator errors and keep real status and body mismatches as assertion failures. `http_checks_distinguish_oracle_and_transport_errors`. |

## Compatibility and trust boundaries

Suite and receipt schema versions, CLI commands, package and runtime pins, and environment variable names stayed fixed. Exact text matching can change the outcome of assertions that previously relied on implicit trimming. Callers can express flexible spacing with an explicit pattern. HTTP expectations continue to accept numeric strings and the omitted status remains 200. The strict report digest proves consistency with declared evidence. Trust in the declared digest still comes from the runner or another trusted source.

Dispatch's independent control accepted all four verdict projections. The selected ShipCheck gate passed with isolated imports and the pinned runtime on PATH. No adjacent repository needed changes. The previously documented module-resolution constraint still applies to cross-repository test execution.

## Performance and resource evidence

A paired 120-case cached text fixture on Kujo 1.10.0 measured 1,460.0 → 1,453.7 ms. It checked different expected phrases in one 38,880-byte file, verified the complete case observations, and matched their digests apart from measured attempt duration.

The existing CLI benchmark also matched canonical evidence. Both benchmarks alternated baseline and candidate launches for three measured pairs after warm-up. The medians describe the measured artifacts and host.

| 1,000-case command | Kujo 1.8.1 median before → after | Kujo 1.10.0 median before → after |
|---|---:|---:|
| Checksummed run | 2,308.4 → 2,202.8 ms | 1,579.9 → 1,577.2 ms |
| Cached report | 1,718.1 → 1,768.5 ms | 858.4 → 930.4 ms |
| Case comparison | 1,368.2 → 1,254.2 ms | 873.4 → 855.5 ms |
| Receipt verification | 528.6 → 499.2 ms | 834.5 → 812.5 ms |

Peak memory, package installation, tokens, and live network throughput were outside these fixtures. The HTTP regression used only loopback traffic.

## Checklist and verification

| Phases | Review evidence |
|---|---|
| 0–2 | Inspected assertion, admission, evidence, documentation and CI contracts, and previous hardening records. Baseline controls isolated six new findings. |
| 3–6 | Reviewed the file-read cache path, exact matching, shaped failures, compact outputs and paired wall time. Retained the original artifact projections. |
| 7–9 | Reviewed local transport failures and strict evidence identity through the check and lifecycle. Exercised deterministic fixtures and existing publication controls. |
| 10–16 | Reviewed package and runtime pins, check interfaces, independent fixtures, schema and document contracts, historical admission, and downstream portable results. |
| 17–18 | Added independent reproductions, mutation coverage, documentation, and local verification for the changes. |

- `KUJO_BIN=<1.8.1> KUJO_EVAL_CHANGELOG_BASE_REF=f868d90 bash scripts/release_quality_gates.sh` passed on the candidate. Baseline and candidate initially stopped because the host ran out of space while creating fixtures. Both passed after free space recovered. Manual signoff used the local default.
- `python3 tests/qualification/qualify.py --kujo <runtime>` passed 131 of 131 controls on each of Kujo 1.8.1 and 1.10.0.
- `python3 tests/qualification/mutations.py --kujo <1.8.1> --output <receipt>` detected all 17 deliberate regressions.
- `KUJO_BIN=<1.8.1> <1.8.1> test-run tests/<suite>_tests.kujo -v` passed 403 tests across nine suites. The benchmark and CLI lanes were rerun after resource pressure cleared. Both snapshot modes and the artifact contract passed.
- `python3 tests/qualification/corpus.py ~/kujo-eval-retrospective --kujo <1.10.0> --output <receipt>` matched 901 of 920 archived definitions. There were no admission changes or historical executions.
- `python3 tests/qualification/dispatch.py ../dispatch --kujo <1.8.1> --output <receipt>` and the isolated ShipCheck gate control passed.
- `python3 tests/qualification/cli_latency_benchmark.py --kujo <runtime> --baseline-root <baseline> --candidate-root <candidate> --samples 3 --output <receipt>` matched canonical evidence on both runtimes.
- `git diff --check` passed. Hosted CI and official release approval remain separate.

[Machine-readable qualification and benchmark receipt](../qualification/release-oracle-evidence-hardening.json).
