"""One fixed input-selection experiment. Print prompts or score a JSON answer."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/moct/skills/moct/scripts"))
from stages import next_wave

GOAL = "Reconcile the West branch only for the signed month-end snapshot."
RULES = ["Use signed counts; ignore provisional counts.", "Missing is null. A counted zero is 0.",
         "Put only known counts in the total. Return JSON only, without markdown."]
TASK = "List A, B and C in counts; give known_total and unknown_count."
CHECK = "All three keys present, unknowns preserved, totals consistent."
SOURCES = {
    "West": "Signed: A=0, B was not counted, C=12. Provisional: A=7, B=9, C=14.",
    "North": "Signed: A=14, B=3, C=7. Provisional: A=15, B=2, C=8.",
    "East": "Signed: A was not counted, B=5, C=0. Provisional: A=11, B=4, C=0.",
    "South": "Signed: A=5, B=1, C=2. Provisional: A=6, B=0, C=3."
}


def stock_sheets():
    # A regional workbook with 128 SKUs per branch, including provisional counts.
    sheets = {}
    for branch, (region, primary) in enumerate(SOURCES.items()):
        other = [f"SKU-{i:03d} signed={(i * 13 + branch) % 97}, provisional={(i * 7) % 83}"
                 for i in range(1, 126)]
        sheets[region] = "\n".join(other[:62] + [primary] + other[62:])
    return sheets


def prompt(scoped, workbook=False):
    sources = stock_sheets() if workbook else SOURCES
    stage = {"id": "report", "task": TASK, "output": "JSON: counts, known_total, unknown_count",
             "inputs": ["West"], "needs": [], "requires": ["text"], "check": CHECK}
    plan = {"goal": GOAL, "keep": RULES, "sources": sources, "stages": [stage],
            "options": [{"id": "same-model", "capabilities": ["text"]}], "current": "same-model"}
    packet = next_wave(plan)["ready"][0]["packet"]
    if not scoped:
        packet["inputs"] = sources
    return json.dumps(packet, ensure_ascii=False)


def grade(answer):
    answer = answer if isinstance(answer, dict) else {}
    counts = answer.get("counts")
    counts = counts if isinstance(counts, dict) else {}
    def integer(value, expected):
        return type(value) is int and value == expected
    return {"keys": set(counts) == {"A", "B", "C"}, "zero": integer(counts.get("A"), 0),
            "unknown": "B" in counts and counts["B"] is None, "signed": integer(counts.get("C"), 12),
            "total": integer(answer.get("known_total"), 12),
            "unknown_count": integer(answer.get("unknown_count"), 1)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["direct", "scoped", "grade"])
    parser.add_argument("--workbook", action="store_true", help="Use four 128-SKU branch sheets")
    args = parser.parse_args()
    mode = args.mode
    if mode == "grade":
        print(json.dumps(grade(json.load(sys.stdin))))
    else:
        print(prompt(mode == "scoped", args.workbook))
