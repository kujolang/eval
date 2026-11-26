# Paired strict verification

From the Eval repository, choose the Kujo binary and create two disposable workspaces. The checkout data are fixed controls prepared by Python. One accepted cart records free shipping and the other records the wrong charge.

```sh
EVAL_ROOT="$PWD"
KUJO_RUNTIME="$(command -v kujo)"
EXAMPLE_ROOT="$(mktemp -d)"
python3 examples/assurance/prepare.py "$EXAMPLE_ROOT/before" --kujo "$KUJO_RUNTIME" --negative
python3 examples/assurance/prepare.py "$EXAMPLE_ROOT/after" --kujo "$KUJO_RUNTIME"
(cd "$EXAMPLE_ROOT/before" && "$KUJO_RUNTIME" run "$EVAL_ROOT/main.kujo" run eval.json --identity identity.json --output-dir out --json)
(cd "$EXAMPLE_ROOT/after" && "$KUJO_RUNTIME" run "$EVAL_ROOT/main.kujo" run eval.json --identity identity.json --output-dir out --json)
"$KUJO_RUNTIME" run "$EVAL_ROOT/main.kujo" compare "$EXAMPLE_ROOT/before/out/last_run.json" "$EXAMPLE_ROOT/after/out/last_run.json"
```

The before command exits 1 with one failed gating assertion. The after command exits 0 with a strict passing gate. Both preserve an identity-bound receipt; the comparison records the changed subject bytes and the case transition. This verifies the fixture's shipping amount. Replace the fixture producer with an actual checkout response and trusted oracle when evaluating application behavior.

Derive the expected receipt digest in the controlled runner and pass it separately to an independent consumer. The Python verifier also recomputes required case coverage and inspects artifact bytes without Kujo.

```sh
RECEIPT="$EXAMPLE_ROOT/after/out/eval-receipt.json"
RECEIPT_DIGEST="$(python3 -c 'import hashlib, pathlib, sys; print(hashlib.sha256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest())' "$RECEIPT")"
python3 tests/qualification/verify_release.py "$RECEIPT" --workspace "$EXAMPLE_ROOT/after" --sha256 "$RECEIPT_DIGEST"
```

In a release workflow export the digest using an access-controlled CI output. Recomputing it after receiving an untrusted bundle does not establish prior integrity. Release approval remains a separate workflow step.
