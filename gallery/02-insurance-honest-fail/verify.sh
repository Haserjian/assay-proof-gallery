#!/usr/bin/env bash
# Scenario 02 succeeds only when the intended coverage claim fails.
set -euo pipefail
cd "$(dirname "$0")"
if [[ "${1:-}" != --installed ]]; then
  python3 -m pip install assay-ai -q
fi
python3 - <<'PY'
import json
import subprocess

cmd = ["assay", "verify-pack", "./proof_pack", "--require-claim-pass", "--json"]
# Assay 1.x can report the signed verdict only. Assay 2 must also reproduce it.
probe = subprocess.run(["assay", "verify-pack", "--help"], capture_output=True,
                       text=True, check=True)
independent = "--rules" in probe.stdout
if independent:
    cmd += ["--rules", "coverage_claim.json"]
run = subprocess.run(cmd, capture_output=True, text=True)
if run.returncode != 1:
    raise SystemExit(f"Expected exit 1, got {run.returncode}. {run.stderr[:300]}")
data = json.loads(run.stdout)
if data.get("verdict") != "HONEST_FAIL" or data.get("claim_check") != "FAIL":
    raise SystemExit(f"Unexpected verdict {data.get('verdict')!r}")
if independent or "claim_review" in data:
    review = data.get("claim_review") or {}
    found = any(r.get("claim_id") == "minimum_receipt_coverage" and r.get("passed") is False
                for r in review.get("results", []))
    if (review.get("basis") != "recomputed" or review.get("attested") != "FAIL"
            or review.get("recomputed") != "FAIL" or not found):
        raise SystemExit("The expected coverage failure was not independently established.")
    print("Verified the minimum receipt coverage failure.")
else:
    print("Signer reported a claim failure. This legacy CLI cannot rerun the rules.")
PY
