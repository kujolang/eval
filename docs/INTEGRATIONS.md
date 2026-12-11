# Workflow integration

Eval supplies an observable case result, an evidence receipt and a v1 workflow projection. It has no required dependency on the ecosystem items below. Pin Eval and the runtime as separate installed components.

| Consumer or companion | Contract and boundary |
|---|---|
| Spec | Export a local suite with Spec and attach stable IDs plus `requirements` references. Eval returns those references per case. Requirement ownership remains with Spec. Older exporters may omit `params` on cases, so compare native admission and schema validation when migrating. |
| Workcell | Run trusted Eval and its oracle in a cell that stages the exact subject and fixtures, then export outputs and bound evidence before cleanup. Supply `workcell_run_id` in the identity. Eval's file guard does not isolate commands. |
| Dispatch | Read `evaluation-result.json`. The v1 schema projects product pass/fail and `indeterminate` with `evaluation_status=blocked` or `error`. The receiving policy decides routing, repair or additional evidence. Its current validator was exercised against four actual projections. [Integration receipt](qualification/dispatch.json) |
| RunLedger | Attach `runledger_id` to the identity and join accounting by that ID. Keep each owner’s units and source classification. No ledger write occurs automatically. |
| Watchdog | Use the bounded importable telemetry projector with an existing trace. It emits the canonical suite verdict and case states, excludes command payloads, and leaves usage/cost unknown. Event IDs include the trace and run. Labels exceeding 160 UTF-8 bytes become digest references. The optional identity stores `watchdog_trace_id`. |
| ShipCheck and release workflows | Require the receipt, verify its trusted digest and enforce strict mandatory coverage before deciding on release. The [independent verifier](../tests/qualification/verify_release.py) demonstrates this contract without requiring ShipCheck itself. |
| Lens and Casefile | Bind a Lens-produced artifact or deterministic browser verdict as a separate case. Retain investigation evidence in Casefile. Do not turn a failure bundle's presence into a behavior verdict. |
| Muzzle | Run Eval under a deliberately configured runner permission policy. Existing command/path policies remain independent of gate policy. |
| Software Factory and other factories | Pass the manifest or external-evaluator artifact from the factory's independent acceptance run. Scope the oracle to each domain, bind the produced evidence and leave workflow and release actions in the factory. Native consumption of this receipt version by all factories remains unverified. |
| Paperclip | The updated adapter accepts exit 2 with a bound `indeterminate` v1 result and explicit `blocked` or `error` status. It retains compatibility with exits 0 and 1 from the current bundled pin. [Candidate qualification](RELEASE_BLOCKERS.md#paperclip-compatibility) |

The independent Dispatch probe reads pinned source in a disposable directory. The strict checkout example uses only Kujo, Python and the filesystem. Other rows describe integration inputs and boundaries established in the repository or retrospective. They do not establish deployment of this upgrade in those tools.
