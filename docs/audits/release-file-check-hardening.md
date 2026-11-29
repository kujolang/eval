# Eval file check hardening

This pass began at clean Eval `main` revision `f4d071a1a17b43f8c3cb48db8325a14d81fd99c0`. The verified implementation is `534813e56d13c04c0e7ac940dbafdd694d61d9d8`. The review traced file observations through the path policy, comparison oracle, row assembly, and performance qualification. Four independent controls reproduced defects on the starting revision. [Verification receipt](../qualification/release-file-check-hardening.json) · [Previous command audit](release-command-evidence-hardening.md)

| ID | Priority | Observed defect | Correction and evidence |
|---|---|---|---|
| F1 | P0 | File sizing decoded text and counted characters. Multibyte text could pass the wrong threshold and binary inputs could fail to produce a size. | Read the regular file's byte-size metadata. The control checks Unicode, binary data, and equality at a strict boundary. |
| F2 | P1 | Invalid thresholds could become a zero-byte threshold or admit a nonsensical negative comparison. | Reject malformed and negative explicit thresholds as invalid input. An omitted threshold still defaults to zero. |
| F3 | P0 | Binary files could fail to compare even when identical. A missing comparison operand appeared as an assertion failure. | Compare binary values and require two regular readable files. The control checks same-size files with equal and unequal bytes and a missing observation. |
| F4 | P0 | The file fast path skipped diagnostic size normalization. It could preserve large diagnostics that the general path bounded. | Bound diagnostics by serialized UTF-8 length for content checks and long paths. The control checks both file fast-path worker configurations and a hooked run against the same retained row and attempt evidence. |

## Compatibility and scope

The CLI flags, public case names, portable schemas, and runtime pin retain their forms. File sizes and equality details now report bytes. Size checks use metadata and equality checks obey the runtime's binary read ceiling. The existing allowlist and path-check behavior apply, including valid bare names. The fast path avoids repeated path parsing when a bare name has no configured allowlist, and retains the full policy path for other inputs. [Check reference](../eval-suite-reference.md)

## Checklist coverage

| Phases | Evidence and disposition |
|---|---|
| 0–2 | Reviewed file assertions, fast and general row paths, native file contracts, tests, and release gates. Consolidated both size comparisons under one byte threshold implementation. |
| 3–4 | Checked the file-size allocation path and the prior 1,000-file timing limit. Matched repeated flat-file probes and size checks with identical inputs. Peak memory was outside the measurement. |
| 5–6 | Applied existing diagnostic trimming consistently before publication and retained status and case identity for automation. The checks use no inference. |
| 7–9 | Tested invalid thresholds, missing observations, binary differences, and diagnostic parity. The path shortcut applies only to bare names without an allowlist. |
| 10–12 | Exercised native and independent verification, portable integration, the release script, and the existing release stress budget. |
| 13–16 | Added the controls to existing release qualification and documented the byte contracts. Package and provider configuration are outside this pass. |
| 17–18 | Applied the fixes above. Exact commands, runtime results, and measurements appear in the receipt. |

## Verification

The candidate passed all 76 independent controls on each of Kujo 1.8.1 and 1.9.0, the local release quality script, the artifact contract, and both standalone snapshot modes. Native qualification passed 399 assertions after a sequential benchmark rerun. The initial benchmark run missed three command timing limits. The local baseline release run timed out on one of its independent controls. That control passed on a targeted rerun. The preceding pass's release-gate evidence for the starting engine is retained separately.

Both revisions passed all six stress assertions in a sequential follow-up. The 1,000-file case measured 14,946 ms on the baseline and 12,681 ms on the candidate against the existing 15,000 ms budget. These observations came from a shared host with changing load. Separate probes verified sparse-file size metadata and parity for bare names, explicit relative paths, and restricted paths. Dispatch accepted all four portable results.

The matched benchmark compared three alternating timed runs per revision after warm-up. All observations agreed. For 250 flat existence probes, median engine time was 1,855 ms on the baseline and 1,852 ms on the candidate. For 24 size checks on a 2 MiB file, medians were 622 ms and 640 ms. The sample ranges overlap. The size implementation uses metadata instead of content reads, while elapsed timings on this host do not establish a speed improvement. [Measurement receipt](../qualification/release-file-check-hardening.json)

## Release boundary

Candidate hosted CI and release signoff remain separate from local qualification. Paperclip passed 17 of 18 assertions with its default watchdog. The single timed-out compatibility test also timed out on the baseline when run alone. The candidate's isolated attempt hit a filesystem space error. All 18 assertions passed with a 20-second diagnostic watchdog. The default compatibility watchdog remains open as a downstream qualification issue.
