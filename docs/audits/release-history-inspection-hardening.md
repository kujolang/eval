# Eval retained run history hardening

Repository `kujolang/eval`, branch `main`, baseline `3df81e153cadb0536d209a139b19fab12fa4dd93`, implementation `a77136be5e2210097a57405883c6382a627fd1b9`. Eval uses the pinned Kujo 1.10.0 runtime and publishes history alongside its receipts and portable workflow results. This pass follows retained history bytes through inspection, admission, and publication. Prior passes covered cached reporting and invalid history syntax.

| ID | Priority | Finding and baseline evidence | Change | Status |
|---|---|---|---|---|
| H1 | P0 | Inspection and live-run admission would accept changed but valid JSON history even when its checksum was recorded. The next run could drop manifest checksums without an explicit new flag. | Verify the same retained bytes that the caller parses and uses. Keep checksum publication enabled for an already-checksummed directory. | Fixed |
| H2 | P0 | Text history described a run with a failed teardown as `1/1 (100%)` and omitted its inconclusive verdict. | Display the recorded gate beside case counts. Mark legacy verdicts unavailable. | Fixed |
| H3 | P2 | Machine users had to ingest all saved history to inspect recent entries. | Add `report --history --last N` with the original retained count and unchanged row order. | Implemented |

## Contracts and trust boundaries

The default JSON history envelope and retained file layout remain compatible. History text now labels the verdict. The optional entry limit projects rows after the existing bounded read and preserves the stored bytes. Checksum verification uses the current manifest to bind retained history and verifies the bytes passed to the reader. Authenticity still depends on custody of that manifest. A missing or changed checksummed history is rejected before setup. Use trusted original bytes for recovery or start with a fresh output directory.

The pass changes no suite configuration, receipt schema, environment variables, command execution permissions, dependencies, or consumer APIs. Live append continues under the existing lease. Cached report and manifest verification keep their established read paths. No downstream repository changes are required.

## Output size

The same 200 retained records produced 51,044 JSON bytes in both full-history views. A candidate view with `--last 5` emitted 1,339 bytes and returned the last five records and total count. A Python oracle checked the exact rows and that the retained history was unmodified. The feature limits response size. The on-disk read stays subject to the existing 8 MiB cap. No runtime or token-count improvement was measured.

## Checklist coverage

| Phases | Review |
|---|---|
| 0–2 | Traced history through the CLI, release gates, manifest builder, receipt consumers, cached report, and publication lease. Reused manifest verification. |
| 3–4 | Kept the existing history byte and run-count limits. Verified the retained bytes already read by the loader and measured output size. |
| 5–6 | Checked compact history and exact legacy output. The optional limit adds progressive disclosure without new model, tool, replay, or retry paths. |
| 7–9 | Tested malformed, missing, modified, and restored history. Checked no setup occurred on rejected input. Kept atomic publication and the current lease. |
| 10–12 | Preserved default JSON and consumer schemas. Added independent process and artifact checks. Kept the pinned runtime and dependencies. |
| 13–16 | Registered coverage in the release suite, updated help and recovery docs, and retained legacy history and manifest readers. |
| 17–18 | Implemented the changes and compared clean baseline and candidate qualification. |

## Verification
- The baseline release script passed. The new independent controls reproduced the misleading teardown history and missing recent-entry option. A separate CLI probe confirmed the baseline accepted changed history for inspection and append, ran setup, and republished without checksums.
- Focused qualification covered recent selection, verdict display, failed admission before setup, missing checksummed history, checksum preservation on a later run, and recovery using the original bytes.
- `KUJO_BIN=<1.10.0> bash scripts/release_quality_gates.sh` passed on both clean clones. Independent qualification passed 164/164 on the baseline and 166/166 on the candidate. Candidate receipt SHA-256 `81f2d9a7e3c7fe74d2edcf65f5981a649daddaf1fd705f140f55003780e5f95e`.
- All 404 native assertions and both snapshot runtime checks passed. `git diff --check` and the artifact guard passed.
- The historical corpus validator admitted the same 901 checksum-matched definitions. Nineteen rows were unavailable or changed. Historical evaluations executed were zero.
- Hosted checks and human release signoff remain separate.
