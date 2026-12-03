"""Read the actual models and recorded usage of a persistent local Codex run."""
import argparse
from collections import defaultdict
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys

sys.dont_write_bytecode = True


def local_database():
    return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "state_5.sqlite"


def receipt_file(directory, thread, turn):
    key = hashlib.sha256((thread + "\n" + turn).encode("utf-8")).hexdigest()
    return Path(directory) / "receipts" / (key + ".md")


def receipt_link(path, lang):
    title = "Итог за весь ход" if lang == "ru" else "Final whole-turn receipt"
    return f"[{title}](<{path}>)"


def inspect(root_id, database, current=False, turn_id=None, details=False):
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        records = db.execute("""
            WITH RECURSIVE family(id) AS (
                SELECT ? UNION SELECT e.child_thread_id FROM thread_spawn_edges AS e
                JOIN family ON e.parent_thread_id = family.id
            )
            SELECT family.id, threads.rollout_path FROM family
            LEFT JOIN threads ON threads.id = family.id
        """, (root_id,)).fetchall()
    result = []
    seen = set()
    active = None
    observed_children = defaultdict(set)
    for thread, filename in sorted(records, key=lambda row: row[0] != root_id):
        if not filename:
            raise ValueError(f"No persisted session for {thread}")
        turns = {}
        context_id = None
        with Path(filename).open(encoding="utf-8") as session:
            for line in session:
                # A session writer may be in the middle of appending the last line.
                if current and not line.endswith("\n"):
                    break
                entry = json.loads(line)
                data = entry["payload"]
                key = data.get("turn_id")
                if entry["type"] == "turn_context":
                    context_id = key
                if details and entry["type"] == "response_item" and context_id in turns:
                    if data.get("role") == "assistant" and data.get("phase") == "final_answer":
                        turns[context_id]["final_text"] = "".join(
                            part.get("text", "") for part in data.get("content", [])
                            if part.get("type") == "output_text")
                        turns[context_id]["final_metered"] = False
                if not key:
                    continue
                turn = turns.setdefault(key, {"model": None, "completed": False, "calls": 0,
                                              "input_tokens": 0, "output_tokens": 0})
                if entry["type"] == "turn_context":
                    turn.update(model=data["model"], effort=data.get("effort"),
                                root_turn_id=data.get("root_turn_id") or key)
                    if thread == root_id:
                        active = key
                elif entry["type"] == "event_msg" and data.get("type") == "task_complete":
                    turn["completed"] = True
                elif entry["type"] == "event_msg" and data.get("type") == "item_completed":
                    item = data.get("item", {})
                    if thread == root_id and item.get("type") == "SubAgentActivity" and item.get("kind") == "started":
                        observed_children[key].add(item.get("agent_thread_id"))
                    if details and item.get("type") == "CommandExecution" and "inspect_run.py" in str(item.get("command", "")):
                        for line in (item.get("aggregated_output") or "").splitlines():
                            if line.startswith("moct · "):
                                turn.setdefault("footers", []).append(line)
                elif entry["type"] == "token_usage_record" and data.get("thread_id") == thread:
                    response = data["response_id"]
                    if not response or response in seen:
                        continue
                    seen.add(response)
                    turn["calls"] += 1
                    if details and "final_text" in turn:
                        turn["final_metered"] = True
                    turn["root_turn_id"] = data.get("root_turn_id") or turn.get("root_turn_id")
                    for key in ("input_tokens", "output_tokens"):
                        value = data["usage"][key]
                        if type(value) is not int or value < 0:
                            raise ValueError("Invalid native token count")
                        turn[key] += value
        if current:
            if turn_id is not None:
                if thread == root_id and turn_id not in turns:
                    raise ValueError("No matching coordinator turn")
                active = turn_id
            if active is None:
                raise ValueError("No current turn in the coordinator session")
            turns = {key: turn for key, turn in turns.items()
                     if (thread == root_id and key == active) or
                     (thread != root_id and turn.get("root_turn_id") == active)}
            if not turns:
                continue
        result.append({"thread": thread, "role": "coordinator" if thread == root_id else "worker",
                       "turns": turns})
    if current and not observed_children[active].issubset({row["thread"] for row in result}):
        raise ValueError("Missing usage for a worker started in this turn")
    return result


def model_shares(rows):
    totals = defaultdict(int)
    completed = True
    for row in rows:
        for turn in row["turns"].values():
            if not turn["model"] or not turn["calls"] or (row["role"] == "worker" and not turn["completed"]):
                raise ValueError("Current turn has incomplete worker/model usage")
            totals[turn["model"]] += turn["input_tokens"] + turn["output_tokens"]
            completed = completed and turn["completed"]
    all_tokens = sum(totals.values())
    if not all_tokens:
        raise ValueError("No recorded model usage")
    return {"scope": "completed_turn" if completed else "before_final_answer", "total_tokens": all_tokens,
            "models": [{"model": model, "tokens": tokens, "percent": round(100 * tokens / all_tokens, 2)}
                       for model, tokens in sorted(totals.items(), key=lambda item: (-item[1], item[0]))]}


def footer(shares, lang="en", final=False, comparison=None, link=None):
    from paired_usage import comparison_text
    if shares is None:
        status = "расход токенов по моделям недоступен" if lang == "ru" else "per-model token usage unavailable"
        return "moct · " + status + " · " + comparison_text(None, lang)
    when = (("итого за ход" if final else "до финального ответа") if lang == "ru"
            else ("whole turn" if final else "before the final answer"))
    unit = "токены" if lang == "ru" else "tokens"
    pieces = [f"moct · {unit} ({when})"]
    for row in shares["models"]:
        pieces.append(f"{row['model']} {row['tokens']} ({row['percent']:.2f}%)")
    if final:
        pieces.append(comparison_text(comparison, lang))
    else:
        pieces.append("сравнение после завершения" if lang == "ru" else "comparison after completion")
    if link:
        pieces.append(receipt_link(link, lang))
    return " · ".join(pieces)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("thread_id", nargs="?")
    parser.add_argument("--current", action="store_true", help="Summarize the current turn of a local Codex thread")
    parser.add_argument("--footer", action="store_true", help="Print the current turn's compact usage line")
    parser.add_argument("--lang", choices=("en", "ru"), default="en")
    parser.add_argument("--pair", type=Path, default=Path(".moct-comparison.json"),
                        help="Evaluator manifest with matching direct and candidate turn IDs and checks")
    parser.add_argument("--receipt", type=Path, help="Link to the final receipt supplied by the active hook")
    parser.add_argument("--database", type=Path,
                        default=local_database())
    args = parser.parse_args()
    try:
        current = args.current or args.footer
        thread_id = args.thread_id or (os.environ.get("CODEX_THREAD_ID") if current else None)
        if not thread_id:
            raise ValueError("No Codex thread ID")
        rows = inspect(thread_id, args.database, current=current)
        if current:
            shares = model_shares(rows)
            if args.footer:
                from paired_usage import matched_pair
                turn_id = next(iter(rows[0]["turns"]))
                final = shares["scope"] == "completed_turn"
                pair = matched_pair(args.pair, args.database, thread_id, turn_id, shares["total_tokens"]) if final else None
                print(footer(shares, args.lang, final, pair, args.receipt))
            else:
                print(json.dumps(shares, ensure_ascii=False))
            sys.exit(0)
        print(json.dumps(rows, indent=2))
        if any(not row["turns"] or any(not t["model"] or not t["completed"] or not t["calls"]
                                       for t in row["turns"].values()) for row in rows):
            parser.exit(1, "Incomplete model, completion or usage evidence.\n")
    except (OSError, sqlite3.Error, ValueError, KeyError) as error:
        if args.footer:
            print(footer(None, args.lang))
            sys.exit(0)
        parser.exit(1, f"Could not verify this Codex run: {error}\n")
