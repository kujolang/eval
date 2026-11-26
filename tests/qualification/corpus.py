#!/usr/bin/env python3
"""Verify and validate historical suite bytes without interpreting any check."""
import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BASELINE = "c1b263a10702c2fa8ab61ed507029a6bfec2e03d"

def source_bytes(entry):
    path = Path(entry["path"]).expanduser()
    if entry["kind"] != "git_definition":
        return path.read_bytes()
    for parent in path.parents:
        if not (parent / ".git").exists():
            continue
        relative = path.relative_to(parent)
        result = subprocess.run(["git", "-C", parent, "show",
                                 f"{entry['revisions'][0]}:{relative}"],
                                capture_output=True, check=False)
        if result.returncode == 0:
            return result.stdout
    raise FileNotFoundError(path)

def matched_bytes(entry, content_cache):
    expected = entry["sha256"]
    try:
        data = source_bytes(entry)
        if sha256(data).hexdigest() == expected:
            return data
    except OSError:
        pass
    if content_cache is not None and len(expected) == 64 and all(ch in "0123456789abcdef" for ch in expected):
        try:
            data = (content_cache / f"{expected}.json").read_bytes()
            if sha256(data).hexdigest() == expected:
                return data
        except OSError:
            pass
    return None

def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("audit_root", type=Path)
    args.add_argument("--kujo", default="kujo")
    args.add_argument("--output", type=Path, required=True)
    args.add_argument("--content-cache", type=Path, help="Optional directory of verified SHA-256.json backups")
    args.add_argument("--retry-omissions", type=Path, help="Validate only unavailable suite IDs from this previous report")
    options = args.parse_args()
    suites = json.loads((options.audit_root / "data/evaluation-suites.json").read_text())
    if options.retry_omissions:
        retry_ids = set(json.loads(options.retry_omissions.read_text())["unavailable_or_changed"])
        suites = [suite for suite in suites if suite["id"] in retry_ids]
    with (options.audit_root / "evidence-ledger.jsonl").open() as stream:
        entries = {item["id"]: item for item in map(json.loads, stream)}
    omitted = []
    with tempfile.TemporaryDirectory(prefix="eval-corpus-") as folder:
        folder = Path(folder)
        selected = []
        for suite in suites:
            for evidence_id in suite["evidence_ids"]:
                item = entries[evidence_id]
                data = matched_bytes(item, options.content_cache)
                if data is None:
                    continue
                path = folder / (suite["id"] + ".json")
                path.write_bytes(data)
                selected.append({"id": suite["id"], "path": str(path)})
                break
            else:
                omitted.append(suite["id"])
        input_path = folder / "index.json"
        input_path.write_text(json.dumps(selected))
        baseline = folder / "baseline"
        baseline.mkdir()
        archive = subprocess.check_output(["git", "-C", ROOT, "archive", BASELINE, "src"])
        with tarfile.open(fileobj=BytesIO(archive)) as files:
            # Archive is generated from the pinned local commit above.
            for member in files:
                if member.isfile():
                    output = baseline / member.name
                    output.parent.mkdir(parents=True, exist_ok=True)
                    output.write_bytes(files.extractfile(member).read())
        wrapper = ROOT / "tests/qualification/validate_corpus.kujo"
        for label, src in [("baseline", baseline), ("candidate", folder / "candidate")]:
            if label == "candidate":
                shutil.copytree(ROOT / "src", src / "src")
            shutil.copy2(wrapper, src / "validate.kujo")
        def validate(src):
            result = subprocess.run([options.kujo, "run", "validate.kujo", str(input_path)],
                                    cwd=src, capture_output=True, text=True, timeout=240, check=True)
            return {row["id"]: row for row in json.loads(result.stdout)}
        before = validate(baseline)
        after = validate(folder / "candidate")
    changes = [
        {"id": key, "accepted_before": before[key]["accepted"], "accepted_after": result["accepted"],
         "diagnostic": result["message"]} for key, result in after.items()
        if before[key]["accepted"] != result["accepted"]
    ]
    summary = {"baseline": BASELINE, "corpus_rows": len(suites), "checked": len(after),
               "available_projects": len({s["project"] for s in suites if s["id"] in after}),
               "before": dict(Counter("accepted" if r["accepted"] else "rejected" for r in before.values())),
               "after": dict(Counter("accepted" if r["accepted"] else "rejected" for r in after.values())),
               "changes": changes, "unavailable_or_changed": omitted, "historical_checks_executed": 0}
    options.output.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("changes", "unavailable_or_changed")}, indent=2))

if __name__ == "__main__":
    main()
