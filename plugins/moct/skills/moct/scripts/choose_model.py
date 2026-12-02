#!/usr/bin/env python3
"""Compare supplied, account-visible model options locally, without a model call."""

import json
import sys
from decimal import Decimal, InvalidOperation


def labels(values):
    if not isinstance(values, list) or not all(isinstance(v, str) and v.strip() for v in values):
        raise ValueError("capabilities and requires must be lists of nonempty strings")
    return set(values)


def quote(option):
    cost = option.get("cost")
    if cost is None:
        return None
    if not isinstance(cost, dict) or not isinstance(cost.get("unit"), str) or not cost["unit"].strip():
        raise ValueError("cost requires a common billing unit and nonnegative amount")
    try:
        value = Decimal(str(cost.get("amount")))
    except InvalidOperation as exc:
        raise ValueError("invalid cost amount") from exc
    if not value.is_finite() or value < 0:
        raise ValueError("invalid cost amount")
    return cost["unit"], value


def choose(request):
    if not isinstance(request, dict) or not isinstance(request.get("options"), list):
        raise ValueError("expected an object with requires and options")
    required = labels(request.get("requires"))
    feasible, excluded, seen = {}, {}, set()
    for option in request["options"]:
        if not isinstance(option, dict):
            raise ValueError("expected a model option")
        name = option.get("id")
        if not isinstance(name, str) or not name.strip() or name in seen:
            raise ValueError("option ids must be nonempty and unique")
        seen.add(name)
        missing = required - labels(option.get("capabilities"))
        if missing:
            excluded[name] = sorted(missing)
        else:
            feasible[name] = quote(option)

    # Different billing units have no shared ordering. Known options in the
    # same unit can still be pruned while an unpriced option stays eligible.
    minima = {}
    for price in feasible.values():
        if price is not None:
            unit, amount = price
            minima[unit] = min(minima.get(unit, amount), amount)
    shortlist = [name for name, price in feasible.items()
                 if price is None or price[1] == minima[price[0]]]
    selected = None
    if not feasible:
        status = "no_fit"
    elif len(feasible) == 1:
        selected = shortlist[0]
        status = "only_fit"
    elif None in feasible.values() or len(minima) != 1:
        status = "cost_unverified"
    else:
        current = request.get("current")
        selected = current if current in shortlist else shortlist[0]
        status = "lowest_cost"
    return {"status": status, "selected": selected, "shortlist": shortlist, "missing": excluded}


if __name__ == "__main__":
    try:
        print(json.dumps(choose(json.load(sys.stdin, parse_float=Decimal)), ensure_ascii=False))
    except (ValueError, RecursionError) as error:
        sys.exit(f"moct: {error}")
