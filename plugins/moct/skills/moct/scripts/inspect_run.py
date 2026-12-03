"""Read the actual models and recorded usage of a persistent local Codex run."""
import argparse
from collections import defaultdict
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys


def inspect(root_id, database, current=False):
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
    for thread, filename in sorted(records, key=lambda row: row[0] != root_id):
        if not filename:
            raise ValueError(f"No persisted session for {thread}")
        turns = {}
        with Path(filename).open(encoding="utf-8") as session:
            for line in session:
                # A session writer may be in the middle of appending the last line.
                if current and not line.endswith("\n"):
                    break
                entry = json.loads(line)
                data = entry["payload"]
                turn_id = data.get("turn_id")
                if not turn_id:
                    continue
                turn = turns.setdefault(turn_id, {"model": None, "completed": False, "calls": 0,
                                                  "input_tokens": 0, "output_tokens": 0})
                if entry["type"] == "turn_context":
                    turn.update(model=data["model"], effort=data.get("effort"),
                                root_turn_id=data.get("root_turn_id") or turn_id)
                    if thread == root_id:
                        active = turn_id
                elif entry["type"] == "event_msg" and data.get("type") == "task_complete":
                    turn["completed"] = True
                elif entry["type"] == "token_usage_record" and data.get("thread_id") == thread:
                    response = data["response_id"]
                    if not response or response in seen:
                        continue
                    seen.add(response)
                    turn["calls"] += 1
                    turn["root_turn_id"] = data.get("root_turn_id") or turn.get("root_turn_id")
                    for key in ("input_tokens", "output_tokens"):
                        turn[key] += data["usage"][key]
        if current:
            if active is None:
                raise ValueError("No current turn in the coordinator session")
            turns = {key: turn for key, turn in turns.items()
                     if (thread == root_id and key == active) or
                     (thread != root_id and turn.get("root_turn_id") == active)}
            if not turns:
                continue
        result.append({"thread": thread, "role": "coordinator" if thread == root_id else "worker",
                       "turns": turns})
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("thread_id", nargs="?")
    parser.add_argument("--current", action="store_true", help="Summarize the current turn of a local Codex thread")
    parser.add_argument("--database", type=Path,
                        default=Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "state_5.sqlite")
    args = parser.parse_args()
    try:
        thread_id = args.thread_id or (os.environ.get("CODEX_THREAD_ID") if args.current else None)
        if not thread_id:
            raise ValueError("No Codex thread ID")
        rows = inspect(thread_id, args.database, current=args.current)
        if args.current:
            print(json.dumps(model_shares(rows), ensure_ascii=False))
            sys.exit(0)
        print(json.dumps(rows, indent=2))
        if any(not row["turns"] or any(not t["model"] or not t["completed"] or not t["calls"]
                                       for t in row["turns"].values()) for row in rows):
            parser.exit(1, "Incomplete model, completion or usage evidence.\n")
    except (OSError, sqlite3.Error, ValueError, KeyError) as error:
        parser.exit(1, f"Could not verify this Codex run: {error}\n")
