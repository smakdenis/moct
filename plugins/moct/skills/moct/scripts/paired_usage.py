#!/usr/bin/env python3
"""Compare exported whole-run usage on the same task and acceptance checks."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys

sys.dont_write_bytecode = True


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
    return count


def compare(baseline, candidate):
    return compare_totals(baseline, candidate, total(baseline), total(candidate))


def compare_totals(baseline, candidate, before, after):
    for field in ("task", "conditions"):
        if not isinstance(baseline.get(field), str) or not baseline[field].strip() or baseline[field] != candidate.get(field):
            raise ValueError(f"compare the same {field}")
    expected = baseline["checks"]
    if not isinstance(expected, dict) or not expected or expected.keys() != candidate["checks"].keys():
        raise ValueError("use identical named acceptance checks")

    for run in (baseline, candidate):
        if any(type(ok) is not bool for ok in run["checks"].values()):
            raise ValueError("checks must be true or false")
    accepted = all(candidate["checks"].values())
    saving = (before - after) / before * 100
    delta = sum(candidate["checks"].values()) - sum(expected.values())
    return {"baseline_tokens": before, "moct_tokens": after, "saved_tokens": before - after,
            "savings_percent": round(saving, 2), "checks_delta": delta,
            "quality_delta_pp": round(100 * delta / len(expected), 2),
            "baseline_passed": sum(expected.values()), "moct_passed": sum(candidate["checks"].values()),
            "checks": len(expected), "accepted": accepted,
            "met_20_percent_target": accepted and saving >= 20}


def comparison_text(result, lang):
    if not result:
        return ("экономия и изменение качества не измерены" if lang == "ru"
                else "token savings and quality change unmeasured")
    saved = result["saved_tokens"]
    label = (("сэкономлено" if saved >= 0 else "перерасход") if lang == "ru"
             else ("tokens saved" if saved >= 0 else "extra tokens"))
    quality = "качество" if lang == "ru" else "quality"
    return (f"{label} {abs(saved)} ({abs(result['savings_percent']):.2f}%) · {quality} "
            f"{result['baseline_passed']}/{result['checks']} → {result['moct_passed']}/{result['checks']} "
            f"({result['quality_delta_pp']:+.2f} {'п.п.' if lang == 'ru' else 'pp'})")


def matched_pair(path, database, thread, turn, current_total):
    """Only score an explicitly supplied pair for this exact task, thread and turn."""
    from inspect_run import inspect, model_shares
    try:
        if path.is_symlink() or path.stat().st_size > 65536:
            return None
        pair = json.loads(path.read_text(encoding="utf-8"))
        base, current = pair["baseline"], pair["candidate"]
        if ((current["thread_id"], current["turn_id"]) != (thread, turn)
                or base["thread_id"] == thread or not base["turn_id"]):
            return None
        usage = model_shares(inspect(base["thread_id"], database, current=True, turn_id=base["turn_id"]))
        if usage["scope"] != "completed_turn":
            return None
        return compare_totals(base, current, usage["total_tokens"], current_total)
    except (OSError, sqlite3.Error, ValueError, TypeError, KeyError, AttributeError):
        return None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--text", choices=("en", "ru"))
    args = parser.parse_args()
    try:
        result = compare(*[json.loads(p.read_text(encoding="utf-8")) for p in (args.baseline, args.candidate)])
        print(comparison_text(result, args.text) if args.text else json.dumps(result, indent=2))
    except (ValueError, KeyError, TypeError, OSError, AttributeError) as e:
        parser.exit(1, f"moct usage: {e}\n")
