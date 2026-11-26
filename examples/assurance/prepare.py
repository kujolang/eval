#!/usr/bin/env python3
"""Prepare offline qualification subjects and immutable evidence for Eval."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess

def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()

def digest(value):
    return sha256(value).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--kujo", type=Path, required=True)
    parser.add_argument("--negative", action="store_true")
    args = parser.parse_args()
    args.workspace.mkdir(parents=True)
    runtime = args.kujo.resolve()
    subject = encode({"cart_subtotal_cents": 5000, "shipping_cents": 499 if args.negative else 0})
    oracle = Path(__file__).read_bytes()
    context = encode({"platform": platform.system(), "machine": platform.machine(),
                      "runtime_version": subprocess.check_output([runtime, "--version"], text=True).strip()})
    (args.workspace / "cart.json").write_bytes(subject)
    (args.workspace / "environment.json").write_bytes(context)
    (args.workspace / "fixture-oracle.py").write_bytes(oracle)
    suite = {
        "name": "Checkout contract", "id": "checkout.shipping/v1",
        "acceptance": {"mode": "strict", "required_groups": ["checkout"]},
        "tests": [{
            "id": "shipping.free-threshold", "name": "Qualifying cart has free shipping",
            "requirement": "mandatory", "groups": ["checkout"], "requirements": ["CHECKOUT-14"],
            "check": "json_value_equals", "params": {
                "path": "cart.json", "json_path": "shipping_cents", "expected": 0, "expected_type": "int"}
        }],
    }
    identity = {
        "subject": {"id": "example.checkout", "path": "cart.json", "sha256": digest(subject)},
        "runtime_sha256": digest(runtime.read_bytes()),
        "environment_sha256": digest(context),
        "oracle_sha256": digest(oracle),
        "evidence": [
            {"path": "fixture-oracle.py", "sha256": digest(oracle), "kind": "immutable"},
            {"path": "environment.json", "sha256": digest(context), "kind": "immutable"},
        ],
        "execution_mode": "deterministic-fixture",
    }
    (args.workspace / "eval.json").write_bytes(encode(suite))
    (args.workspace / "identity.json").write_bytes(encode(identity))

if __name__ == "__main__":
    main()
