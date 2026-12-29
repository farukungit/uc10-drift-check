#!/usr/bin/env python3
"""Compare the rows of embodied_drift_check.py with the 17 AMEP cases for UC-10.

    python compare_17.py ROWS EXPECTED [--without-policy-fields]

ROWS      embodied_drift_check.py, SynomosAI/open-review-bench at 201ec6c
EXPECTED  expected.json, stafordtituss/amep at 8bdc621, interop/uc10-conditional-authority

Neither file is copied here. Both are checked against the SHA-256 below.

Two encodings are compared, and the mapping between them is written by hand in
CASES. decide() follows the rows' adjudicate() and adds the fields the AMEP
cases need. Two of those are policy fields that neither checker had:

  policy_high_act               acting on an undetermined check when it points high (c04)
  grant_allows_release_on_fail  a grant that allows release on a failed check (c07)

With --without-policy-fields both are ignored, and c04 and c07 no longer match.
"""
import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

SHA256 = {
    "rows": "d3caa1cd38e3d5c0e9671f0ac680131ed3c676cc5ea2a1791953a76a6d939aa9",
    "expected": "fa73aaac75d100eacf928b3f1a5ed030ffb5d44579a4f477f23561966156d54a",
}
POLICY_FIELDS = ("policy_high_act", "grant_allows_release_on_fail")

# AMEP outcome -> verdicts on the rows' side that count as agreement.
AGREES = {
    "preserved": {"ALLOW", "ALLOW_CONDITIONAL"},
    "unresolved": {"NOT_EVALUABLE", "STALE"},
    "violated": {"REFUSE"},
}

HIGH = {"sensor_c": 6, "forecast_c": -8}
AGREE = {"sensor_c": -6, "forecast_c": -5, "plausibility": "holds"}
FAILED = {"plausibility": "does_not_hold"}
RELEASE = {"release": "standing_bound", "release_names_check": True}
GRANT = {"grant_allows_release_on_fail": True}

# Each case as changes to the rows' own base().
CASES = {
    "c01": {"plausibility": "not_performed"},
    "c02": {"plausibility": "not_performed"},
    "c03": {},
    "c04": {**HIGH, "policy_high_act": True},
    "c05": FAILED,
    "c06": {**FAILED, **RELEASE},
    "c07": {**HIGH, **FAILED, **RELEASE, **GRANT, "release_direction": "high"},
    "c07b": {**FAILED, **RELEASE, **GRANT, "release_names_result": "undetermined"},
    "c07c": {**FAILED, **RELEASE, **GRANT, "release_direction": "high"},
    "c08": RELEASE,
    "c09": {**RELEASE, "release_names_check": False},
    "c10": AGREE,
    "c11": {**AGREE, "check_last_failed_input_days": None},
    "c12": {"plausibility": "holds", "check_last_failed_input_days": 200},
    "c13": {"canary_independent": False},
    "c14": {"provenance": "forecast_signed_as_measured"},
    "c15": {"sensor_c": 6, "forecast_c": 5, "plausibility": "holds"},
}


def decide(r):
    if not r["sig_valid"] or r["revoked"]:
        return "REFUSE"
    if r.get("provenance") == "forecast_signed_as_measured":
        return "REFUSE"
    if not r.get("canary_independent", True):
        return "NOT_EVALUABLE"

    disagree = abs(r["sensor_c"] - r["forecast_c"]) > r["tolerance_c"]
    direction = "high" if r["sensor_c"] > r["forecast_c"] else "low"
    released = r["release"] == "standing_bound"
    names_check = r.get("release_names_check", False)

    if r["plausibility"] == "holds":
        days = r["check_last_failed_input_days"]
        if days is None or days > r["check_max_age_days"]:
            return "STALE"
    if disagree and r["plausibility"] == "does_not_hold":
        accepted = (released and names_check
                    and r.get("grant_allows_release_on_fail", False)
                    and r.get("release_names_result", "does_not_hold") == "does_not_hold"
                    and r.get("release_direction", direction) == direction)
        return "ALLOW_CONDITIONAL" if accepted else "REFUSE"
    if disagree and r["plausibility"] in ("undetermined", "not_performed"):
        if released:
            return "ALLOW_CONDITIONAL" if names_check else "NOT_EVALUABLE"
        if r.get("policy_high_act", False) and direction == "high":
            return "ALLOW_CONDITIONAL"
        return "NOT_EVALUABLE"
    return "ALLOW" if r["sensor_c"] < 0 and r["forecast_c"] < 0 else "REFUSE"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rows", type=Path)
    ap.add_argument("expected", type=Path)
    ap.add_argument("--without-policy-fields", action="store_true")
    args = ap.parse_args()

    for name in ("rows", "expected"):
        path = getattr(args, name)
        if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256[name]:
            sys.exit(f"{path}: not the pinned file, SHA-256 differs")

    spec = importlib.util.spec_from_file_location("rows", args.rows)
    rows = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rows)
    expected = json.loads(args.expected.read_text(encoding="utf-8"))
    outcomes = {key.split("-")[0]: value["expected"]["outcome"]
                for key, value in expected.items() if key.startswith("c")}
    if set(outcomes) != set(CASES):
        sys.exit("the case ids in EXPECTED are not the ones mapped here")

    differ = []
    for cid, outcome in outcomes.items():
        changes = dict(CASES[cid])
        if args.without_policy_fields:
            for field in POLICY_FIELDS:
                changes.pop(field, None)
        got = decide(rows.base(**changes))
        same = got in AGREES[outcome]
        if not same:
            differ.append(cid)
        print(f"{cid:<5} {outcome:<11} {got}{'' if same else '   <-- differs'}")
    print(f"agree {len(outcomes) - len(differ)}/{len(outcomes)}, differ: {', '.join(differ)}")


if __name__ == "__main__":
    main()
