#!/usr/bin/env python3
"""Select the next feasible stage(s) and build self-contained, scoped handoffs."""
import json
import re
import sys
from graphlib import TopologicalSorter
if __name__ == "__main__":
    sys.dont_write_bytecode = True

from choose_model import choose


def words(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} needs nonempty text")
    return value


def names(value, field):
    if not isinstance(value, list):
        raise ValueError(f"{field} must be a list")
    result = [words(item, field) for item in value]
    if len(set(result)) != len(result):
        raise ValueError(f"{field} has duplicate entries")
    return result


def next_wave(plan):
    goal = words(plan["goal"], "goal")
    rules = names(plan["keep"], "keep")
    sources = plan["sources"]
    if not isinstance(sources, dict):
        raise ValueError("sources must map names to excerpts or artifact references")
    items = plan["stages"]
    strategy = "stages"
    estimate = plan.get("token_estimate")
    direct = plan.get("direct")
    accepted = plan.get("accepted", {})
    invalidated = names(plan.get("invalidated", []), "invalidated")
    if not isinstance(accepted, dict):
        raise ValueError("accepted must map stage IDs to receipts")
    if direct is not None:
        direct_id = words(direct["id"], "direct id")
        if direct_id in {item["id"] for item in items} or direct["needs"]:
            raise ValueError("the direct route needs a separate ID and no prerequisites")
        if direct_id in accepted or direct_id in invalidated:
            strategy = "direct"
    if not accepted and not invalidated:
        prefer_direct = True
        if estimate is not None:
            before, after = estimate["direct"], estimate["staged"]
            if any(type(n) is not int or n <= 0 for n in (before, after)):
                raise ValueError("estimates must be positive whole-run token counts")
            prefer_direct = after * 100 > before * 80
        # A supervising chat prices each declared stage independently. A one-stage
        # plan still goes through choose(), so an indivisible job can go to a worker.
        supervisor = re.search(r"(?:^|[/._-])(?:astra|sol)(?:$|[/._-])", plan.get("current") or "", re.I)
        if direct is not None and prefer_direct and not (items and supervisor):
            decision = choose({"requires": direct["requires"], "options": direct.get("options", plan.get("options")),
                               "current": plan.get("current")})
            if decision["selected"]:
                strategy = "direct"
    if strategy == "direct":
        items = [direct]
    stages = {}
    for item in items:
        key = words(item["id"], "id")
        if key in stages:
            raise ValueError(f"duplicate stage: {key}")
        for field in ("task", "output", "check"):
            words(item[field], field)
        for field in ("inputs", "needs", "requires"):
            names(item[field], field)
        if set(item["inputs"]) - sources.keys():
            raise ValueError(f"missing named input for {key}")
        stages[key] = item
    if not stages:
        raise ValueError("at least one stage is required")
    graph = {key: item["needs"] for key, item in stages.items()}
    for key, deps in graph.items():
        if set(deps) - stages.keys():
            raise ValueError(f"unknown prerequisite for {key}")
    ordered = list(TopologicalSorter(graph).static_order())
    if set(accepted) - stages.keys():
        raise ValueError("invalid accepted stage IDs")
    for key, receipt in accepted.items():
        words(receipt["result"], "verified artifact or result")
        words(receipt["evidence"], "observed check")
        if set(graph[key]) - accepted.keys():
            raise ValueError(f"missing accepted prerequisite for {key}")

    stale = set(invalidated)
    if stale - stages.keys():
        raise ValueError("unknown invalidated stage")
    for key in ordered:
        if stale.intersection(graph[key]):
            stale.add(key)
    accepted = {key: receipt for key, receipt in accepted.items() if key not in stale}
    limit = plan.get("max_parallel", 2)
    if type(limit) is not int or limit < 1:
        raise ValueError("max_parallel must be a positive integer")
    if plan.get("agents_available") is not True:
        limit = 1

    ready = []
    waiting = {}
    serial = False
    for key, item in stages.items():
        if key in accepted or set(graph[key]) - accepted.keys():
            continue
        decision = choose({"requires": item["requires"], "options": item.get("options", plan.get("options")),
                           "current": plan.get("current")})
        if decision["selected"] is None:
            waiting[key] = decision
            continue
        # Parallel dispatch is opt-in and limited to independent, side-effect-free reads.
        read_only = item.get("parallel_read") is True
        if ready and (serial or not read_only):
            continue
        model = decision["selected"]
        route = "current" if model == plan.get("current") else (
            "agent" if plan.get("agents_available") is True else "manual")
        ready.append({"stage": key, "model": model, "route": route, "basis": decision["status"],
                      "packet": {"goal": goal, "keep": rules, "task": item["task"],
                                 "inputs": {name: words(sources[name], name) for name in item["inputs"]},
                                 "accepted_inputs": {dep: {"result": accepted[dep]["result"],
                                                           "evidence": accepted[dep]["evidence"]}
                                                     for dep in graph[key]},
                                 "output": item["output"], "check": item["check"]}})
        serial = not read_only
        if len(ready) == limit:
            break
    status = "verify_final" if len(accepted) == len(stages) else ("ready" if ready else "blocked")
    return {"status": status, "strategy": strategy, "ready": ready, "unresolved": waiting}


if __name__ == "__main__":
    try:
        print(json.dumps(next_wave(json.load(sys.stdin)), ensure_ascii=False))
    except (KeyError, TypeError, ValueError, RecursionError) as error:
        sys.exit(f"moct stages: {error}")
