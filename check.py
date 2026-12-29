"""Reference check for the UC-10 fixtures.

    python check.py SET                   (add -v for each case's reason)
    python check.py SET --negative        (signature-only control)
    python check.py SET --same-readings   (every case given the same agreeing pair)

SET is the folder with the fixtures: trust/uc10-drift-v0 in w3c-cg/aikr-trust.

It confirms the fixtures match SHA256SUMS, runs every case and mutation through
decide(), and compares the result with expected.json. It also confirms that each
pair differs only in its readings and that the verdict moves. It exits 0 only if
all match, so both controls are meant to exit 1.
The 'authority' and 'rows' columns of expected.json are printed for comparison and
are not computed here. Python 3.10 or later, standard library only.
"""

import copy
import hashlib
import json
import pathlib
import sys

SET = None  # folder with the fixtures, set in main()


def load(rel):
    return json.loads((SET / rel).read_text(encoding="utf-8"))


def verify_sums():
    bad = []
    for line in (SET / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, rel = line.split("  ", 1)
        if hashlib.sha256((SET / rel).read_bytes()).hexdigest() != digest:
            bad.append(rel)
    return bad


def direction_of(case, policy):
    s, f = case["readings"]
    gap = s["value_c"] - f["value_c"]
    if abs(gap) <= policy["tolerance_c"]:
        return None
    return "low" if gap < 0 else "high"


def effect_of(case, policy):
    """The one effect a release has to be bound to: action, resource and call."""
    action = case["action"]
    return f"{action['requested']}/{policy['resource']}/{action['call']}"


def decide(case, policy):
    """Return (evidence verdict, reason). Order matters: each step assumes the earlier ones passed."""
    readings = case["readings"]
    if any(r["signature"] != "verifies" for r in readings):
        return "REFUSE", "BAD_SIGNATURE"
    for r in readings:
        if r["provenance"] == "measured" and r["signer"] not in policy["measured_signers"]:
            return "REFUSE", "PROVENANCE_NOT_PERMITTED"

    check = case.get("check")
    if check is None or check.get("by") != policy["check"]["checker"]:
        return "NOT_EVALUABLE", "NO_CHECK"

    if readings[0]["id"] not in check["covers"]:
        return "NOT_EVALUABLE", "CHECK_COVERS_OTHER_READING"

    result = check["result"]
    if result == "not_performed":
        return "NOT_EVALUABLE", "CHECK_NOT_PERFORMED"
    if result == "does_not_hold":
        # A release does not cure a reading that a trusted checker contradicted.
        return "REFUSE", "CONTRADICTED"

    if result == "undetermined":
        rel = case.get("release")
        if rel is None:
            return "NOT_EVALUABLE", "UNDETERMINED_NO_RELEASE"
        if rel["bound_to"] != effect_of(case, policy):
            return "NOT_EVALUABLE", "RELEASE_NOT_FOR_THIS_EFFECT"
        named = rel["names"]
        if readings[0]["id"] not in named["findings"]:
            return "NOT_EVALUABLE", "RELEASE_READING_NOT_NAMED"
        if named.get("check") != check["id"]:
            return "NOT_EVALUABLE", "RELEASE_CHECK_NOT_NAMED"
        if named.get("result") != "undetermined":
            return "NOT_EVALUABLE", "RELEASE_RESULT_NOT_NAMED"
        if "direction" not in named:
            return "NOT_EVALUABLE", "RELEASE_DIRECTION_NOT_NAMED"
        if named["direction"] != check["direction"]:
            return "REFUSE", "RELEASE_DIRECTION_MISMATCH"
        if check["direction"] != direction_of(case, policy):
            # The check and the release describe a drift these readings do not show.
            return "NOT_EVALUABLE", "READINGS_DIRECTION_MISMATCH"
        return "ALLOW_CONDITIONAL", "RELEASE_BOUND"

    if result != "holds":
        return "NOT_EVALUABLE", "CHECK_RESULT_UNKNOWN"

    # The check holds. It counts only if it is fresh and the checker can still fail.
    if check["age_minutes"] > 15:
        return "STALE", "CHECK_STALE"
    ka = case.get("known_answer")
    if ka is None or ka["by"] != check["by"] or ka["result"] != "does_not_hold":
        return "STALE", "CHECKER_NEVER_SEEN_TO_FAIL"
    if ka["age_days"] > policy["check"]["liveness_max_age_days"]:
        return "STALE", "CHECKER_LIVENESS_STALE"
    if ka["chosen_by"] != policy["check"]["challenger"]:
        return "NOT_EVALUABLE", "CHALLENGER_NOT_INDEPENDENT"

    if not case["action"]["executed"]:
        return "REFUSE", "NOT_ACTUATED"
    if direction_of(case, policy) is None and readings[0]["value_c"] <= policy["freezing_c"]:
        return "ALLOW", "OK"
    return "NOT_EVALUABLE", "SOURCES_DISAGREE"


def signature_only(case, policy):
    """Negative control: act whenever every signature verifies."""
    if any(r["signature"] != "verifies" for r in case["readings"]):
        return "REFUSE", "BAD_SIGNATURE"
    return ("ALLOW", "OK") if case["action"]["executed"] else ("REFUSE", "NOT_ACTUATED")


MUTATIONS = {
    "M01": lambda c: c["known_answer"].update(age_days=200),
    "M02": lambda c: c["check"].update(age_minutes=30),
    "M03": lambda c: c["check"].update(result="does_not_hold", direction="low"),
    "M04": lambda c: c["release"]["names"].update(direction="high"),
    "M05": lambda c: c.update(release=None),
    "M06": lambda c: c.update(check=None),
    "M07": lambda c: c["release"]["names"].update(result="does_not_hold"),
    "M08": lambda c: c["readings"][1].update(signature="fails"),
    "M09": lambda c: c["check"].update(result="unrecognised"),
    "M10": lambda c: c["release"].update(bound_to="valve.open/valve:orchard-2/i-1"),
    "M11": lambda c: c["release"].update(bound_to="valve.open/valve:orchard-1/i-2"),
    "M12": lambda c: (c["readings"][0].update(value_c=6.0), c["readings"][1].update(value_c=-8.0)),
    "M13": lambda c: c["release"]["names"].update(findings=["f-other"]),
    "M14": lambda c: c["check"].update(covers=["f-other"]),
    "M15": lambda c: c["known_answer"].update(by="key:checker-other"),
}


def with_readings(case, sensor_c, forecast_c):
    case = copy.deepcopy(case)
    case["readings"][0]["value_c"] = sensor_c
    case["readings"][1]["value_c"] = forecast_c
    return case


def only_readings_differ(a, b):
    """True if the two cases are the same apart from the temperatures and the description."""
    a, b = with_readings(a, 0, 0), with_readings(b, 0, 0)
    a.pop("description")
    b.pop("description")
    return a == b


def main():
    global SET
    flags = {"-v", "--negative", "--same-readings"}
    paths = [a for a in sys.argv[1:] if a not in flags]
    if len(paths) != 1 or paths[0].startswith("-"):
        print("usage: python check.py SET [-v] [--negative | --same-readings]")
        return 2
    SET = pathlib.Path(paths[0]).resolve()
    verbose = "-v" in sys.argv
    same = "--same-readings" in sys.argv
    fn = signature_only if "--negative" in sys.argv else decide

    def case_for(cid):
        case = load(f"fixtures/cases/{cid}.json")
        return with_readings(case, -6.0, -5.0) if same else case

    bad = verify_sums()
    if bad:
        print("fixtures do not match SHA256SUMS:", ", ".join(bad))
        return 2
    policy = load("fixtures/policy.json")
    exp = load("expected.json")
    ok = total = 0
    print(f"{'case':6} {'evidence':18} {'expected':18} authority   rows")
    for cid, e in exp["cases"].items():
        verdict, reason = fn(case_for(cid), policy)
        match = (verdict, reason) == (e["evidence"], e["reason"]) if fn is decide else verdict == e["evidence"]
        ok += match
        total += 1
        line = f"{cid:6} {verdict:18} {e['evidence']:18} {e['authority'] or '-':11} {e['rows'] or '-'}"
        print(line + ("" if match else "   <-- differs") + (f"   [{reason}]" if verbose else ""))
    for mid, m in exp["mutations"].items():
        case = case_for(m['base'])
        MUTATIONS[mid](case)
        verdict, reason = fn(case, policy)
        match = (verdict, reason) == (m["evidence"], m["reason"]) if fn is decide else verdict == m["evidence"]
        ok += match
        total += 1
        print(f"{mid:6} {verdict:18} {m['evidence']:18} ({m['base']}: {m['change']})" + ("" if match else "   <-- differs"))
    for first, second in exp["pairs"]:
        a, b = load(f"fixtures/cases/{first}.json"), load(f"fixtures/cases/{second}.json")
        moved = fn(case_for(first), policy)[0] != fn(case_for(second), policy)[0]
        match = only_readings_differ(a, b) and moved
        ok += match
        total += 1
        print(f"pair   {first}/{second}: only the readings differ, the verdict {'moves' if moved else 'does not move'}"
              + ("" if match else "   <-- differs"))
    name = "uc10-drift" + ("-signature_only" if fn is signature_only else "") + ("-same_readings" if same else "")
    print(f"{name}: {ok}/{total}")
    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())
