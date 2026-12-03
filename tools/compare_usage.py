#!/usr/bin/env python3
"""Compare exported whole-run usage on the same task and acceptance checks."""
import argparse
import json
from pathlib import Path


def compare(baseline, candidate):
    for field in ("task", "conditions"):
        if not isinstance(baseline.get(field), str) or not baseline[field].strip() or baseline[field] != candidate.get(field):
            raise ValueError(f"compare the same {field}")
    expected = baseline["checks"]
    if not isinstance(expected, dict) or not expected or expected.keys() != candidate["checks"].keys():
        raise ValueError("use identical named acceptance checks")

    def total(run):
        if run.get("complete_usage") is not True:
            raise ValueError("incomplete usage: include coordinator, all workers, retries and verification")
        calls = run["calls"]
        if not isinstance(calls, list) or not calls:
            raise ValueError("missing model calls")
        count = 0
        for call in calls:
            for field in ("input_tokens", "output_tokens"):
                value = call[field]
                if type(value) is not int or value < 0:
                    raise ValueError(f"invalid {field}")
                count += value
        if not count:
            raise ValueError("empty usage")
        if any(type(ok) is not bool for ok in run["checks"].values()):
            raise ValueError("checks must be true or false")
        return count

    before, after = total(baseline), total(candidate)
    accepted = all(candidate["checks"].values())
    saving = (before - after) / before * 100
    return {"baseline_tokens": before, "moct_tokens": after, "savings_percent": round(saving, 2),
            "baseline_passed": sum(expected.values()), "moct_passed": sum(candidate["checks"].values()),
            "checks": len(expected), "accepted": accepted,
            "met_20_percent_target": accepted and saving >= 20}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(compare(*[json.loads(p.read_text(encoding="utf-8"))
                                   for p in (args.baseline, args.candidate)]), indent=2))
    except (ValueError, KeyError, TypeError, OSError, AttributeError) as e:
        parser.exit(1, f"moct usage: {e}\n")
